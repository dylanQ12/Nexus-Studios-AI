from calendar import Calendar, monthrange
from datetime import date, timedelta
from functools import wraps
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.views.decorators.debug import sensitive_post_parameters
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Count, F, Value, Sum
from django.db.models.functions import Concat
from django.views.decorators.cache import never_cache
from django.urls import reverse
from urllib.parse import urlencode
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.models import User
from apps.portal.models import Gallery
from apps.public_site.models import Inquiry
from apps.billing.balances import balances
from .models import Contact, Production, Assignment, FollowUp


def manager(fn):
    @never_cache
    @login_required
    @wraps(fn)
    def check(request,*args,**kwargs):
        if not request.user.manager:
            raise PermissionDenied
        return fn(request,*args,**kwargs)
    return check


def clients():
    return User.objects.filter(role="client",is_superuser=False)


def common(section):
    today=timezone.localdate()
    data = dict(section=section, today=today, unanswered=Inquiry.objects.filter(handled=False).count())
    if section in ("home", "deliveries"):
        data.update(Gallery.objects.exclude(stage="done").aggregate(
            active=Count("pk"),
            late=Count("pk", filter=Q(due__lt=today)),
            soon=Count("pk", filter=Q(due__range=(today, today+timedelta(days=6)))),
        ))
    return data


def calendar_data(request,today):
    try:
        year,month=map(int,request.GET.get("mes","").split("-"))
        if not 1900<=year<=2200:
            raise ValueError
        start=date(year,month,1)
    except ValueError:
        start=today.replace(day=1)
    last=start.replace(day=monthrange(start.year,start.month)[1])
    dates={}
    for g in Gallery.objects.filter(Q(date__range=(start,last))|Q(due__range=(start,last))).only("date","due","stage","title").order_by("title","pk"):
        for day,label in [(g.date,"Evento"),(g.due,"Entregada" if g.stage=="done" else "Entrega")]:
            if day and start<=day<=last:
                dates.setdefault(day,[]).append((label,g))
    for task in Assignment.objects.filter(due__range=(start,last)).exclude(state="done").select_related("owner").only("project_id","due","title","owner__username"):
        dates.setdefault(task.due,[]).append(("Tarea",task))
    for call in FollowUp.objects.filter(next_date__range=(start,last),inquiry__handled=False).select_related("inquiry").only("next_date","inquiry__name"):
        dates.setdefault(call.next_date,[]).append(("Contacto",call))
    selection=today if start<=today<=last else min(dates,default=start)
    try:
        selected = date.fromisoformat(request.GET.get("dia", ""))
        if start <= selected <= last:
            selection = selected
    except ValueError:
        pass
    cells=[(day,dates.get(day,[])) for day in Calendar().itermonthdates(start.year,start.month)]
    return dict(activity_days=sorted(dates),month=start,prev=start-timedelta(days=1),next=last+timedelta(days=1),
                cells=cells,selection=selection,week="L M X J V S D".split())


def paginate(request,qs):
    return Paginator(qs,12).get_page(request.GET.get("page"))


def home(request):
    if not request.user.manager:
        tasks=Assignment.objects.filter(owner=request.user).select_related("project").only(
            "title","state","due","project__title")
        done=request.GET.get("estado")=="done"
        tasks=tasks.filter(state="done") if done else tasks.exclude(state="done")
        return render(request,"space.html",dict(area="Panel del equipo",my_tasks=paginate(request,tasks),
            done=done,today=timezone.localdate()))
    ctx=common("home")
    ctx["pending_tasks"]=Assignment.objects.exclude(state="done").count()
    ctx.update(calendar_data(request,ctx["today"]))
    return projects(request,ctx)


def projects(request,ctx):
    today=ctx["today"]
    term=request.GET.get("q","").strip()[:100]
    mode=request.GET.get("estado","active")
    groups={"active":~Q(stage="done"),"late":Q(due__lt=today)&~Q(stage="done"),
            "soon":Q(due__range=(today,today+timedelta(days=6)))&~Q(stage="done"),
            "done":Q(stage="done"),"missing":Q(due=None)&~Q(stage="done"),"all":Q()}
    if mode not in groups:
        mode="active"
    qs=Gallery.objects.filter(groups[mode]).select_related("client","production").order_by(F("due").asc(nulls_last=True),"title","pk")
    if term:
        qs=qs.annotate(full=Concat("client__first_name", Value(" "), "client__last_name")).filter(Q(full__icontains=term)|Q(title__icontains=term)|Q(client__username__icontains=term)|Q(client__first_name__icontains=term)|Q(client__last_name__icontains=term))
    ctx.update(page=paginate(request,qs),q=term,mode=mode,choices=zip(groups,["En curso","Vencidas","Próximos 7 días","Entregadas","Sin fecha","Todas"]))
    return render(request,"desk.html",ctx)


@manager
def deliveries(request):
    return projects(request,common("deliveries"))


@manager
def directory(request):
    ctx=common("clients")
    term=request.GET.get("q","").strip()[:100]
    qs=clients().select_related("contact").annotate(total=Count("gallery")).order_by("username")
    if term:
        qs=qs.annotate(full=Concat("first_name", Value(" "), "last_name")).filter(Q(full__icontains=term)|Q(username__icontains=term)|Q(email__icontains=term)|Q(first_name__icontains=term)|
                     Q(last_name__icontains=term)|Q(contact__phone__icontains=term)|Q(contact__city__icontains=term))
    return render(request,"desk.html",dict(ctx,page=paginate(request,qs),q=term))


def listing(request, default, job=None):
    # Only rebuild internal list URLs, never redirect to a supplied address.
    options = {"home": ("dashboard", "Panel del equipo"), "deliveries": ("desk_deliveries", "Entregas"),
               "clients": ("desk_clients", "Clientes"), "inbox": ("desk_inbox", "Solicitudes")}
    origin = request.GET.get("origen")
    if job and origin == "client":
        return dict(back=reverse("desk_client", args=[job.client_id]), back_label="Ficha del cliente")
    if default != "deliveries" or origin != "home":
        origin = default
    route, label = options[origin]
    params = {k: request.GET[k][:100] for k in ("q", "estado", "page", "mes", "dia") if request.GET.get(k)}
    url = reverse(route)
    if params:
        url += "?" + urlencode(params)
    if origin == "home":
        url += "#agenda" if request.GET.get("agenda") else "#proyectos"
    return dict(back=url, back_label=label)


class ContactForm(forms.ModelForm):
    class Meta:
        model=Contact
        fields=["phone","city","notes"]
        widgets={"notes":forms.Textarea(attrs={"rows":3})}


@manager
def client(request,pk):
    person=get_object_or_404(clients(),pk=pk)
    form=ContactForm(request.POST if request.method=="POST" else None,instance=Contact.objects.filter(client=person).first())
    if request.method=="POST" and form.is_valid():
        Contact.objects.update_or_create(client=person,defaults=form.cleaned_data)
        messages.success(request,"Ficha actualizada.")
        return redirect(request.get_full_path())
    quotes=balances().filter(client=person).annotate(paid_total=Sum("entries__amount",filter=Q(entries__kind="pay"),default=0)).only("service","state","valid").order_by("-pk")
    return render(request,"desk.html",dict(common("client"),**listing(request,"clients"),person=person,form=form,
        docs=quotes,due=sum(d.balance for d in quotes),jobs=Gallery.objects.filter(client=person).only("stage","title")))


class PlanForm(forms.ModelForm):
    class Meta:
        model=Production
        fields=["photos","photos_done","videos","videos_done","published"]

    def clean(self):
        d=super().clean()
        for name in ("photos","videos"):
            if d.get(name+"_done",0)>d.get(name,0):
                self.add_error(name+"_done","El avance supera la cantidad prevista.")
        return d


@manager
@transaction.atomic
def plan(request,pk):
    job=get_object_or_404(Gallery.objects.select_for_update() if request.method=="POST" else Gallery.objects.all(),pk=pk)
    from .operations import Schedule
    schedule_post=request.method=="POST" and request.POST.get("action")=="schedule"
    schedule=Schedule(request.POST if schedule_post else None,instance=job)
    if schedule_post and schedule.is_valid():
        job.save(update_fields=["date","due","stage"])
        messages.success(request,"Fechas y etapa actualizadas. Si usas Google Calendar, vuelve a enviar los cambios.")
        return redirect(request.get_full_path())
    if schedule_post:
        job.refresh_from_db()
    form=PlanForm(request.POST if request.method=="POST" and not schedule_post else None,instance=Production.objects.filter(project=job).first())
    if request.method=="POST" and form.is_valid():
        Production.objects.update_or_create(project=job,defaults=form.cleaned_data)
        messages.success(request,"Avance guardado. La etapa y los archivos de la galería se conservan.")
        return redirect(request.get_full_path())
    return render(request,"desk.html",dict(common("plan"),**listing(request,"deliveries",job),job=job,form=form,schedule=schedule,assignments=job.assignments.select_related("owner")))


@manager
def inbox(request):
    term=request.GET.get("q","").strip()[:100]
    mode=request.GET.get("estado")=="done"
    qs=Inquiry.objects.select_related("service","followup").filter(handled=mode).order_by("-created","-pk")
    if term:
        qs=qs.filter(Q(name__icontains=term)|Q(email__icontains=term)|Q(service__name__icontains=term))
    return render(request,"desk.html",dict(common("inbox"),q=term,mode="done" if mode else "open",page=paginate(request,qs)))


@manager
@require_POST
def handle(request,pk):
    inquiry=get_object_or_404(Inquiry,pk=pk)
    if request.POST.get("action") in ("close","open"):
        inquiry.handled=request.POST["action"]=="close"
        inquiry.save(update_fields=["handled"])
        messages.success(request,"Solicitud actualizada.")
    return redirect(listing(request,"inbox")["back"])


class AddClient(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")


@sensitive_post_parameters()
@manager
def new_client(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    initial={}
    source=request.GET.get("solicitud","")
    if source.isascii() and source.isdigit() and len(source)<12:
        inquiry=get_object_or_404(Inquiry,pk=int(source))
        first,_,last=inquiry.name.partition(" ")
        initial=dict(email=inquiry.email,first_name=first,last_name=last)
    form = AddClient(request.POST if request.method == "POST" else None,initial=initial)
    if request.method == "POST" and form.is_valid():
        person = form.save(commit=False)
        person.role = User.Role.CLIENT
        person.is_superuser = person.is_staff = False
        person.save()
        messages.success(request, "Cuenta creada. Ya puedes completar la ficha del cliente.")
        return redirect("desk_client", pk=person.pk)
    return render(request, "desk.html", dict(common("new_client"), form=form))
