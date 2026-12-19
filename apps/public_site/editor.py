from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from apps.dashboard.desk import manager, common
from apps.portfolio.models import Brand, WebDraft, PageVersion
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404

SECTIONS = dict(obra="Portafolio", servicios="Servicios", estudio="Estudio",
                preguntas="Preguntas", contacto="Contacto")
GROUPS = {}
DEFAULT = {}
FIELDS = {}


def text(group, key, label, initial, size=90):
    GROUPS.setdefault(group, []).append(key)
    DEFAULT[key] = initial
    FIELDS[key] = forms.CharField(label=label, max_length=size,
        widget=forms.Textarea(attrs={"rows":3}) if size > 110 else forms.TextInput())


text("Portada", "tag", "Especialidad", "Fotografía y cine", 28)
text("Portada", "line1", "Título · primera línea", "Del concepto", 30)
text("Portada", "line2", "Segunda línea", "a la", 20)
text("Portada", "accent", "Texto en cursiva", "emoción.", 22)
text("Portada", "intro", "Presentación", "Bodas, retratos y cine para marcas en El Oro.", 130)
text("Portada", "cta", "Botón de contacto", "Cotizar proyecto", 24)
text("Portafolio y servicios","work","Título del portafolio","Historias en imágenes.")
text("Portafolio y servicios","offer","Título de servicios","¿Qué quieres contar?")
text("Portafolio y servicios","summary","Descripción","Elige un servicio para ver qué incluye. Si aún estás definiendo la idea, cuéntanos dónde y cuándo te gustaría realizarla.",420)
text("El estudio","studio","Nombre","Nexus Studios.")
text("El estudio","bio","Biografía","Soy Mario Quintanilla, fotógrafo y director de Nexus Studios. Desde Santa Rosa, en El Oro, llevo más de ocho años contando historias con imágenes.",1200)
text("El estudio","story","Enfoque","En una boda me interesa tanto lo que dicen los novios como el gesto de quien los escucha. Por eso, antes de elegir un plano, quiero saber qué te gustaría recordar.",900)
text("El estudio","alt","Descripción de la foto","Cámara y lentes de fotografía",140)
text("Contacto y redes","contact","Título","Hablemos de tu idea.")
text("Contacto y redes","note","Invitación","Cuéntanos la fecha, la ciudad y qué quieres fotografiar o grabar. Te responderemos con disponibilidad y una propuesta.",450)
text("Contacto y redes","place","Ubicación al pie","Santa Rosa · Ecuador")
text("Contacto y redes","footer","Firma al pie","Nexus Studios",45)
text("Buscadores y redes","title","Título de la página","Nexus Studios — Fotografía y cine en El Oro")
text("Buscadores y redes","description","Descripción","Bodas, eventos, retratos y producción audiovisual en Santa Rosa y toda la provincia de El Oro, Ecuador.",200)
text("Buscadores y redes","share","Título al compartir","Nexus Studios · Fotografía y cine en El Oro")
text("Buscadores y redes","snippet","Descripción al compartir","Explora nuestro portafolio y cotiza tu boda, sesión o producción audiovisual en El Oro, Ecuador.",240)

for key, field in {
    "phone":forms.RegexField(r"^[1-9][0-9]{7,14}$",label="WhatsApp · código de país y número",required=False,
        help_text="Sin + ni espacios. Vacío usa el número del servidor.",error_messages={"invalid":"Escribe de 8 a 15 dígitos con el código de país."}),
    "no_phone":forms.BooleanField(label="Ocultar WhatsApp",required=False),
    "email":forms.EmailField(label="Correo público",required=False),
    **{n.lower():forms.URLField(label=n,required=False,assume_scheme="https",max_length=240)
       for n in ("Instagram","Facebook","YouTube","TikTok")}
}.items():
    GROUPS["Contacto y redes"].append(key)
    FIELDS[key] = field
    DEFAULT[key] = False if key=="no_phone" else ""

DEFAULT["faq"] = [
    ["¿Dónde trabajan?", "Tenemos sede en Santa Rosa y cubrimos toda la provincia de El Oro, Ecuador."],
    ["¿Cómo recibo mis fotos?", "Compartimos una galería digital privada. En tu propuesta detallamos las descargas, impresiones y demás entregables."],
    ["¿Cómo consulto disponibilidad?", "Indícanos la fecha y el lugar en el formulario. La solicitud de cotización no reserva la fecha."]]
for i,(key,name) in enumerate(SECTIONS.items(),1):
    DEFAULT.update({key+"_label":name,key+"_order":i,key+"_show":True,key+"_nav":key!="preguntas"})
    FIELDS[key+"_label"]=forms.CharField(max_length=16,label="Nombre en el menú")
    FIELDS[key+"_order"]=forms.IntegerField(min_value=1,max_value=99,label="Orden")
    for suffix,label in [("_show","Visible"),("_nav","Menú")]:
        FIELDS[key+suffix]=forms.BooleanField(required=False,label=label)
DEFAULT["ai"]=True
FIELDS["ai"]=forms.BooleanField(required=False,label="Mostrar Nexus AI en el menú")


STYLES = {
    "palette": ("Paleta", [("nexus","Azul Nexus"),("pine","Bosque"),("amber","Ámbar"),("mono","Grafito")]),
    "display": ("Tipografía de títulos", [("jakarta","Plus Jakarta Sans"),("inter","Inter"),("serif","Georgia · editorial")]),
    "scale": ("Tamaño de títulos", [("normal","Original"),("compact","Compacto")]),
}
for key,(label,choices) in STYLES.items():
    DEFAULT[key]=choices[0][0]
    FIELDS[key]=forms.ChoiceField(label=label, choices=choices)


class Content(forms.Form):
    revision=forms.IntegerField(widget=forms.HiddenInput,min_value=0)
    def clean(self):
        data=super().clean()
        for key in ("instagram","facebook","youtube","tiktok"):
            if data.get(key) and not data[key].lower().startswith("https://"):
                self.add_error(key,"Usa un enlace HTTPS.")
        return data


Editor=type("Editor",(Content,),dict(FIELDS))


class Question(forms.Form):
    question=forms.CharField(label="Pregunta",max_length=150)
    answer=forms.CharField(label="Respuesta",max_length=700,widget=forms.Textarea(attrs={"rows":2}))


Questions=forms.formset_factory(Question,extra=1,can_order=True,can_delete=True,max_num=30,validate_max=True,absolute_max=31)


def layout(data,gallery):
    items=[]
    for key in sorted(SECTIONS,key=lambda k:data[k+"_order"]):
        if not data[key+"_show"] or (key=="obra" and not gallery) or (key=="preguntas" and not data["faq"]):
            continue
        items.append(dict(key=key,label=data[key+"_label"],nav=data[key+"_nav"]))
    return items


@manager
@require_http_methods(["GET","POST"])
def edit(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    draft=WebDraft.objects.first()
    brand=Brand.objects.first()
    if request.method=="POST" and request.POST.get("action")=="restore":
        with transaction.atomic():
            row,_=WebDraft.objects.select_for_update().get_or_create(pk=1)
            if row.data or str(row.revision)!=request.POST.get("revision"):
                messages.error(request,"Hay un borrador o cambios recientes. Revisa el editor antes de recuperar otra versión.")
            else:
                key=forms.IntegerField(min_value=1,max_value=2**63-1)
                try:
                    version_id=key.clean(request.POST.get("version"))
                except forms.ValidationError:
                    messages.error(request,"Selecciona una versión del historial.")
                    return redirect("web_editor")
                version=get_object_or_404(PageVersion,pk=version_id)
                row.data={**DEFAULT,**version.data}
                row.revision+=1
                row.save()
                messages.success(request,"Versión recuperada como borrador. La página pública sigue igual.")
        return redirect("web_editor")
    data={**DEFAULT,**(draft.data if draft and draft.data else brand.page if brand else {})}
    post=request.POST if request.method=="POST" else None
    form=Editor(post,initial=dict(data,revision=draft.revision if draft else 0))
    faq=Questions(post,prefix="faq",initial=[dict(question=q,answer=a) for q,a in data["faq"]])
    if post is not None and post.get("action")=="discard":
        with transaction.atomic():
            row=WebDraft.objects.select_for_update().filter(pk=1).first()
            if row and row.data and str(row.revision)==post.get("revision"):
                row.data={}
                row.revision+=1
                row.save()
                messages.success(request,"Borrador descartado. La página pública sigue igual.")
            else:
                messages.error(request,"El borrador cambió. Comprueba la versión actual.")
        return redirect("web_editor")
    if post is not None and form.is_valid() and faq.is_valid():
        action=post.get("action")
        if action not in ("save","publish","preview"):
            form.add_error(None,"Elige una acción válida.")
        else:
            payload=dict(form.cleaned_data)
            revision=payload.pop("revision")
            payload["faq"]=[[f.cleaned_data["question"],f.cleaned_data["answer"]] for f in faq.ordered_forms]
            with transaction.atomic():
                row,_=WebDraft.objects.select_for_update().get_or_create(pk=1)
                if revision!=row.revision:
                    form.add_error(None,"Otra pestaña guardó cambios. Recarga antes de continuar.")
                else:
                    if action=="publish":
                        current,_=Brand.objects.select_for_update().get_or_create(pk=1)
                        previous={**DEFAULT,**current.page}
                        if previous!=payload:
                            PageVersion.objects.create(data=previous,archived_by=request.user.get_username())
                            current.page=payload
                            current.save(update_fields=["page"])
                    row.data={} if action=="publish" else payload
                    row.revision+=1
                    row.save()
                    if action=="preview":
                        return redirect("web_preview")
                    messages.success(request,"Página publicada." if action=="publish" else "Borrador guardado.")
                    return redirect("web_editor")
    rows=[(title,[form[key+s] for s in ("_order","_label","_show","_nav")]) for key,title in SECTIONS.items()]
    return render(request,"desk.html",dict(common("web"),form=form,faq=faq,rows=rows,brand=brand,draft=draft,
        history=Paginator(PageVersion.objects.order_by("-pk"),6).get_page(request.GET.get("history")),
        groups=[(title,[form[k] for k in keys]) for title,keys in GROUPS.items()]))


@manager
def preview(request,version=None):
    if not request.user.is_superuser:
        raise PermissionDenied
    from .views import home
    if version is not None:
        return home(request,preview_data=get_object_or_404(PageVersion,pk=version).data)
    draft=WebDraft.objects.first()
    return home(request,preview_data=draft.data if draft else {})
