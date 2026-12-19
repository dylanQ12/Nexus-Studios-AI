from uuid import UUID
from datetime import datetime, timedelta, time
from .generation import generate, sync_iter
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q
from django.http import JsonResponse, StreamingHttpResponse, Http404
from django.shortcuts import render, get_object_or_404
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from apps.ai import providers
from apps.ai.direction import direction, PROFILES
from apps.ai.policy import assigned as allowed, local_reply, tune, CLIENT_PROMPT
from apps.knowledge.models import Article
from django.utils import timezone
from django.db.models import Sum
from apps.knowledge.search import answer
from django.db import transaction
from .branches import Branches
from .models import Thread, Turn, Usage
from .rendering import render_answer


def today_window():
    start = timezone.make_aware(datetime.combine(timezone.localdate(), time.min))
    return {"created__gte": start, "created__lt": start + timedelta(days=1)}


def scope(user):
    if not user.is_authenticated:
        return "public"
    return "super" if user.is_superuser else user.role


def mine(user):
    if not user.is_authenticated:
        return Thread.objects.none()
    return Thread.objects.filter(owner=user,scope=scope(user))


@never_cache
def page(request):
    counts = Usage.objects.filter(user_id=request.user.pk, **today_window()).aggregate(
        i=Sum("input_tokens"), o=Sum("output_tokens")) if request.user.is_superuser else {}
    return render(request,"chat.html",{"engines":allowed(request.user),"scope":scope(request.user),
        "tokens":(counts.get("i") or 0)+(counts.get("o") or 0)})


@never_cache
def history(request):
    threads=mine(request.user).filter(archived=request.GET.get("archive")=="1")
    q=request.GET.get("q","").strip()[:90]
    if q:
        threads=threads.filter(Q(title__icontains=q)|Q(turns__question__icontains=q)|
                               Q(turns__answer__icontains=q)).distinct()
    try:
        offset = min(max(0, int(request.GET.get("offset", 0))), 10**9)
    except ValueError:
        offset = 0
    rows = list(threads.order_by("-favorite","-updated","pk").values("id","title","favorite","archived")[offset:offset+101])
    return JsonResponse({"threads":rows[:100],"more":len(rows)>100})


@never_cache
@transaction.atomic
def detail(request,pk):
    threads = mine(request.user)
    if request.method == "POST":
        threads = threads.select_for_update()
    thread=get_object_or_404(threads,pk=pk)
    if request.method=="POST":
        action=request.POST.get("action")
        if action=="rename" and request.POST.get("title","").strip():
            thread.title=request.POST["title"].strip()[:90]
        elif action in ("favorite","archived"):
            setattr(thread,action,not getattr(thread,action))
        elif action=="version":
            thread.tip = Branches(thread).select(request.POST.get("turn", ""))
            thread.save(update_fields=["tip"])
        elif action=="draft":
            if not request.user.is_superuser:
                raise Http404
            tid=Branches(thread).parse(request.POST.get("turn",""))
            turn=get_object_or_404(thread.turns,pk=tid,status="done")
            if len(turn.question)>140 or not 1<=len(turn.answer)<=3000:
                return JsonResponse({"error":"Usa una pregunta de hasta 140 caracteres y una respuesta de hasta 3000."},status=400)
            fields=dict(title=turn.question,body=turn.answer,active=False,public=False)
            article=Article.objects.filter(**fields).first() or Article.objects.create(**fields)
            return JsonResponse({"url":f"/admin/knowledge/article/{article.pk}/change/"})
        elif action=="delete":
            thread.delete()
            return JsonResponse({"deleted":True})
        else:
            return JsonResponse({"error":"Acción no válida."},status=400)
        if action != "version":
            thread.save()
    tree = Branches(thread)
    items=[dict(pk=t.pk,versions=tree.versions(t.pk),question=t.question,html=render_answer(t.answer,t.provider!="catalog"),
                status=t.status,profile=t.profile,engine=t.engine_id,model=t.model if request.user.is_superuser else "") for t in thread.turns.filter(pk__in=tree.path[:80]).order_by("pk")]
    return JsonResponse({"tip":tree.tip,"title":thread.title,"items":items,"favorite":thread.favorite,"archived":thread.archived})


@require_POST
def probe(request):
    if not request.user.is_superuser:
        raise Http404
    provider=request.POST.get("provider")
    if provider not in providers.BASE:
        raise Http404
    try:
        return JsonResponse({"models":providers.discover(provider)})
    except Exception:
        return JsonResponse({"error":"Sin conexión. Revisa el servicio o la clave en el servidor."},status=503)


@never_cache
@require_POST
@transaction.atomic
def ask(request):
    user=request.user
    q=request.POST.get("question","").strip()
    if not 1<=len(q)<=4000 or "\x00" in q:
        return JsonResponse({"error":"Escribe entre 1 y 4000 caracteres."},status=400)
    key="nx4:"+salted_hmac("quota",str(user.pk or request.META.get("REMOTE_ADDR",""))).hexdigest()
    preview=request.POST.get("remote")=="check"
    if preview: key+=":preview"
    auto=request.POST.get("remote")=="auto"
    if auto:
        key+=":auto"
    if not cache.add(key,1,60) and cache.incr(key)>12:
        return JsonResponse({"error":"Espera un minuto antes de volver a intentarlo."},status=429)
    thread=None
    if request.POST.get("thread"):
        try:
            pk=UUID(request.POST["thread"])
        except ValueError:
            raise Http404
        thread=get_object_or_404(mine(user).select_for_update(),pk=pk,archived=False)
    tree = Branches(thread)
    parent = tree.tip
    revision = request.POST.get("revise", "")
    if thread and "tip" in request.POST and request.POST["tip"] != str(tree.tip or ""):
        return JsonResponse({"error":"La conversación cambió. Vuelve a abrirla antes de enviar."},status=409)
    if revision:
        target = tree.parse(revision)
        if target not in tree.path:
            raise Http404
        parent = tree.parents[target]
    engine=None
    choice=request.POST.get("engine","")
    if choice:
        if not choice.isascii() or not choice.isdigit() or len(choice)>9:
            raise Http404
        engine=get_object_or_404(allowed(user),pk=int(choice))
    result=local_reply(user,q,bool(engine and engine.premium),preview)
    if result is not None:
        engine=None
    if preview:
        return JsonResponse({"remote":bool(engine and engine.provider=="router")})
    if engine and engine.provider=="router":
        if auto:
            return JsonResponse({"remote":True})
        if request.POST.get("remote") not in ("yes","direct"):
            return JsonResponse({"error":"Confirma el envío a OpenRouter."},status=400)
        if not engine.premium:
            get_user_model().objects.select_for_update().only("pk").get(pk=user.pk)
            window=today_window()
            used=Usage.objects.filter(user=user,provider="router",**window).count()
            pending=Turn.objects.filter(thread__owner=user,provider="router",status="pending",**window).count()
            if used+pending>=20:
                return JsonResponse({"error":"Llegaste al límite diario de 20 consultas externas. Puedes seguir consultando datos del estudio."},status=429)
    if not engine and result is None:
        result=answer(user,q)
    messages=[]
    profile = request.POST.get("profile","general") if engine and engine.premium else "general"
    if profile not in PROFILES:
        return JsonResponse({"error":"Especialidad no válida."}, status=400)
    if engine:
        limit, remaining=tune(engine,request.POST.get("quality","deep" if profile=="script" else "fast"))
        messages=[{"role":"system","content":direction(profile) if engine.premium else CLIENT_PROMPT}]
        if thread and request.POST.get("memory") != "off":
            previous=thread.turns.filter(pk__in=tree.ancestors(parent),status="done",engine=engine,provider=engine.provider,
                                         model=engine.model).only("question","answer").order_by("-pk")[:limit]
            history=[]
            for prev in previous:
                if len(prev.question)>=remaining:
                    break
                snippet=prev.answer[:remaining-len(prev.question)]
                remaining-=len(prev.question)+len(snippet)
                history.insert(0,[{"role":"user","content":prev.question},{"role":"assistant","content":snippet}])
            for pair in history:
                messages.extend(pair)
        messages.append({"role":"user","content":q})
    turn=None
    if user.is_authenticated:
        if not thread:
            thread=Thread.objects.create(owner=user,scope=scope(user),title=" ".join(q.split())[:70])
        turn=Turn.objects.create(thread=thread,previous=parent,question=q,engine=engine,profile=profile,
                                 provider=engine.provider if engine else "catalog",
                                 model=engine.model if engine else "Datos del estudio")
        thread.tip = turn.pk
        thread.save(update_fields=["tip","updated"])
    iterator=generate(str(thread.pk) if thread else None,turn,user.pk,q,engine,messages,result,user.is_superuser)
    response=StreamingHttpResponse(iterator if hasattr(request,"scope") else sync_iter(iterator),
                                   content_type="text/event-stream; charset=utf-8")
    response["X-Accel-Buffering"]="no"
    response["Cache-Control"]="no-store, no-transform"
    return response
