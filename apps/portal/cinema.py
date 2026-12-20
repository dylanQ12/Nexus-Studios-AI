from django import forms
from django.db import transaction
from django.db.models import F, OuterRef, Subquery
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_http_methods
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from apps.portfolio.admin import photo
from .models import Asset, Gallery, Cut, Marker
from .admin import Batch
from .studio import studio_only
from .stream import movie


def videos(user):
    query=Asset.objects.filter(video=True)
    if user.is_superuser:
        return query
    if user.internal:
        return query.none()
    return query.filter(gallery__in=Gallery.available(user))


def initial(item):
    return Cut.objects.get_or_create(asset=item,number=1,defaults={
        "name":item.name,"source":item.preview.name,"original":item.original.name})[0]


@studio_only
@require_safe
def board(request):
    latest=Cut.objects.filter(asset=OuterRef("pk")).order_by("-number")
    items=videos(request.user).select_related("gallery__client").annotate(
        version=Subquery(latest.values("number")[:1]),decision=Subquery(latest.values("status")[:1]))
    return render(request,"video_room.html",{"board":True,"items":items.order_by("-pk")})


@never_cache
@login_required
@require_safe
def media(request,pk,number,kind):
    item=get_object_or_404(videos(request.user),pk=pk)
    cut=get_object_or_404(item.cuts,number=number)
    try:
        if kind=="poster" and cut.poster:
            return FileResponse(cut.poster.open("rb"),content_type="image/webp")
        if kind=="main":
            return movie(request,cut.source)
        if kind in cut.variants:
            cut.source.name=cut.variants[kind]
            return movie(request,cut.source)
    except FileNotFoundError:
        raise Http404
    raise Http404


@never_cache
@login_required
@require_http_methods(["GET","POST"])
def room(request,pk):
    item=get_object_or_404(videos(request.user).select_related("gallery"),pk=pk)
    studio=request.user.is_superuser
    if request.method=="POST":
        return change(request,item,studio)
    latest=item.cuts.order_by("-number").first() or initial(item)
    number=request.GET.get("v",str(latest.number))
    if not number.isascii() or not number.isdigit() or len(number)>9:
        raise Http404
    cut=latest if int(number)==latest.number else get_object_or_404(item.cuts,number=int(number))
    return render(request,"video_room.html",dict(item=item,studio=studio,cut=cut,
        current=cut.pk==latest.pk,versions=item.cuts.order_by("-number"),
        markers=cut.markers.all(),account=request.user.pk))


def change(request,item,studio):
    action=request.POST.get("action")
    if action not in (("poster","replace") if studio else ("play","note","changes","approved")):
        return HttpResponse(status=403)
    if action in ("poster","replace"):
        file=request.FILES.get("file")
        if not file:
            return HttpResponseBadRequest("Falta el archivo.")
        try:
            if action=="poster":
                image=photo(file)
            else:
                if not file.name.lower().endswith(".mp4"):
                    raise forms.ValidationError("Se requiere MP4.")
                original,preview,_,name=Batch().clean([file])[0]
        except forms.ValidationError as exc:
            return HttpResponseBadRequest(" ".join(exc.messages),content_type="text/plain")
    with transaction.atomic():
        locked=get_object_or_404(videos(request.user).select_for_update(),pk=item.pk)
        latest=locked.cuts.order_by("-number").first() or initial(locked)
        if action=="play":
            target=locked.cuts.filter(pk=request.POST.get("cut")) if request.POST.get("cut","").isdigit() and len(request.POST["cut"])<18 and request.POST["cut"].isascii() else locked.cuts.none()
            if not target.update(plays=F("plays")+1):
                raise Http404
            return HttpResponse(status=204)
        if str(latest.pk)!=request.POST.get("cut"):
            return HttpResponse("Hay una versión más reciente. Vuelve a abrir el video.",status=409)
        if action=="replace":
            locked.original=original
            locked.preview=preview
            locked.name=name
            locked.save(update_fields=["original","preview","name"])
            Cut.objects.create(asset=locked,number=latest.number+1,source=locked.preview.name,
                               original=locked.original.name,name=name)
        elif action=="poster":
            latest.poster=image
            latest.save(update_fields=["poster"])
        elif latest.status!="pending":
            return HttpResponse("Esta versión ya se revisó.",status=409)
        elif action=="note":
            raw=request.POST.get("second","")
            text=request.POST.get("text","").strip()
            if (not text or len(text)>600 or "\x00" in text or not raw.isascii() or
                not raw.isdigit() or len(raw)>6 or (latest.duration and int(raw)>latest.duration)):
                return HttpResponseBadRequest("Comprueba el tiempo y el comentario.")
            Marker.objects.create(cut=latest,second=int(raw),text=text)
        else:
            if action=="changes" and not latest.markers.exists():
                return HttpResponseBadRequest("Añade una indicación antes de solicitar cambios.")
            latest.status=action
            latest.decided=timezone.now()
            latest.save(update_fields=["status","decided"])
    return redirect("cinema",pk=item.pk)
