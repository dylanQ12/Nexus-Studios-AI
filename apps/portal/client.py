from calendar import Calendar
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO

from django import forms
from django.contrib import messages
from django.db.models import Count, Prefetch, Q, Sum, Max, Subquery, OuterRef
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe, require_http_methods
from django.db import transaction
from PIL import Image, ImageOps

from apps.billing.balances import balances
from .models import Gallery, Asset, ClientSpace
from .views import client_only


class Profile(forms.Form):
    nickname=forms.CharField(label="Nombre para el saludo",max_length=45,required=False)
    photo=forms.FileField(label="Fotografía de perfil",required=False,
                          widget=forms.FileInput(attrs={"accept":"image/jpeg,image/png,image/webp"}))
    remove=forms.BooleanField(label="Quitar mi fotografía",required=False)

    def clean_photo(self):
        file=self.cleaned_data["photo"]
        if not file:
            return None
        if file.size>5*1024**2:
            raise forms.ValidationError("El archivo supera 5 MB.")
        try:
            with Image.open(file,formats=["JPEG","PNG","WEBP"]) as im:
                if im.width*im.height>20000000 or getattr(im,"is_animated",False):
                    raise forms.ValidationError("Usa una imagen fija de hasta 20 megapíxeles.")
                img=ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"),(240,240))
                output=BytesIO()
                img.save(output,"WEBP",quality=86,exif=b"",icc_profile=None)
                return output.getvalue()
        except (Image.DecompressionBombError,OSError,ValueError) as exc:
            raise forms.ValidationError("Elige una imagen JPG, PNG o WebP válida.") from exc

    def clean(self):
        data=super().clean()
        if data.get("photo") and data.get("remove"):
            self.add_error("remove","Elige cambiar la foto o quitarla.")


@client_only
@require_safe
def portrait(request):
    image=ClientSpace.objects.filter(owner=request.user).values_list("photo",flat=True).first()
    if not image:
        raise Http404
    return HttpResponse(bytes(image),content_type="image/webp")


def overview(user):
    video=Asset.objects.filter(gallery_id=OuterRef("pk"),video=True).order_by("-pk")
    projects=list(Gallery.available(user).select_related("production","selection").defer("selection__picks").annotate(
        latest_video=Subquery(video.values("pk")[:1]),
        videos_count=Count("assets",filter=Q(assets__removed=False,assets__video=True)),
        total=Count("assets",filter=Q(assets__removed=False)),
        last_file=Max("assets__pk",filter=Q(assets__removed=False)),
        favorites=Count("assets",filter=Q(assets__removed=False,assets__favorite=True))
    ).prefetch_related(Prefetch("assets",queryset=Asset.objects.filter(video=False).exclude(preview="").only(
        "pk","gallery_id").order_by("-cover","position","pk")[:1],to_attr="covers")))
    docs=list(balances().filter(client=user,state__in=["sale","open"]).annotate(
        payments=Sum("entries__amount",filter=Q(entries__kind="pay"),default=0),
        credits=Sum("entries__amount",filter=Q(entries__kind="credit"),default=0)
    ).order_by("-pk"))
    projects.sort(key=lambda w:w.stage==Gallery.Stage.DONE)
    alerts=[]
    events=[]
    today=timezone.localdate()

    def add(label,detail,link,stamp):
        key=sha256(str((label,detail,link,stamp)).encode()).hexdigest()
        alerts.append(dict(label=label,detail=detail,link=link,key=key))

    for work in projects:
        work.step=Gallery.Stage.values.index(work.stage)+1
        work.finished=work.stage==Gallery.Stage.DONE
        work.late=bool(work.due and work.due<today and not work.finished)
        link=work.get_absolute_url()
        add(work.title,work.get_stage_display()+" · "+str(work.total)+(" archivo" if work.total==1 else " archivos"),
            link,(work.last_file,work.note,work.date,work.due,work.download))
        if work.expires and work.expires<=timezone.now()+timedelta(days=7):
            add(work.title,"Acceso hasta "+timezone.localtime(work.expires).strftime("%d/%m/%Y · %H:%M"),link,work.expires)
        if work.date:
            events.append((work.date,"Evento",work))
        if work.due and not work.finished:
            events.append((work.due,"Entrega prevista",work))
    for doc in docs:
        if doc.state=="sale" or doc.valid>=today:
            add(doc.code+" · "+doc.service,"Proforma disponible" if doc.state=="open" else
                ("Saldo pendiente" if doc.balance else "Saldo pagado o compensado"),
                reverse("bill",args=[doc.pk]),(doc.balance,doc.payments,doc.valid))
    events.sort(key=lambda e:e[0])
    return projects,docs,events,alerts


def calendar_data(value,events):
    today=timezone.localdate()
    try:
        month=date.fromisoformat(value+"-01")
        if not 1900<=month.year<=2100:
            raise ValueError
    except ValueError:
        month=today.replace(day=1)
    listing=[e for e in events if e[0].replace(day=1)==month]
    days={e[0] for e in listing}
    return dict(month=month,
                previous=month-timedelta(days=1) if month>date(1900,1,1) else None,
                following=month+timedelta(days=32) if month<date(2100,12,1) else None,
                weeks=[[(d,d in days) for d in week] for week in Calendar().monthdatescalendar(month.year,month.month)],
                listing=listing,today=today)


@client_only
@require_POST
@transaction.atomic
def mark_read(request):
    space,_=ClientSpace.objects.select_for_update().defer("photo").get_or_create(owner=request.user)
    keys=request.POST.get("seen","").split(",")
    space.seen=list(dict.fromkeys([k for k in keys if len(k)==64 and k.isalnum()]+space.seen))[:500]
    space.save(update_fields=["seen"])
    return back(request,"news")


def back(request, anchor):
    month=calendar_data(request.GET.get("mes",""),[])["month"]
    return redirect(f"{reverse('portal')}?mes={month:%Y-%m}#{anchor}")


@client_only
@require_http_methods(["GET","HEAD","POST"])
def home(request):
    list(messages.get_messages(request))
    space=ClientSpace.objects.defer("photo").filter(owner=request.user).first()
    form=Profile(request.POST if request.method=="POST" else None,request.FILES or None,
                 initial={"nickname":space.nickname if space else ""})
    if request.method=="POST" and form.is_valid():
        data=form.cleaned_data
        updates={"nickname":data["nickname"]}
        if data["photo"] or data["remove"]:
            updates.update(photo=data["photo"] or b"",has_photo=bool(data["photo"]))
        ClientSpace.objects.update_or_create(owner=request.user,defaults=updates)
        request.session["client_profile_saved"]=request.user.pk
        return back(request,"profile")
    projects,docs,events,alerts=overview(request.user)
    seen=set(space.seen if space else [])
    for alert in alerts:
        alert["new"]=alert["key"] not in seen
    alerts.sort(key=lambda item:not item["new"])
    unread=[a for a in alerts if a["new"]]
    return render(request,"client.html",dict(saved=request.session.pop("client_profile_saved",None)==request.user.pk,space=space,form=form,projects=projects,docs=docs,
        unread=unread,keys=",".join(a["key"] for a in unread),alerts=alerts,
        pending=sum(not w.finished for w in projects),ready=[w for w in projects if w.download and w.total],
        balance=sum(d.balance for d in docs),paid=sum(d.payments for d in docs if d.state=="sale"),
        upcoming=next((e for e in events if e[0]>=timezone.localdate()),None),
        **calendar_data(request.GET.get("mes",""),events)))
