from apps.portfolio.views import showcase
import re
from django import forms
from django.templatetags.static import static
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.cache import cache
from django.db.models import Prefetch
from django.shortcuts import render, redirect
from django.utils.crypto import salted_hmac
from django.views.decorators.http import require_POST
from apps.services.models import Service, Package
from .models import Inquiry


class Quote(forms.ModelForm):
    package = forms.ModelChoiceField(
        queryset=Package.objects.filter(visible=True, service__visible=True),
        label="Paquete (opcional)", required=False, empty_label="Quiero asesoría")

    def clean(self):
        data = super().clean()
        plan = data.get("package")
        if plan and plan.service_id != getattr(data.get("service"), "pk", None):
            self.add_error("package", "Elige un paquete del servicio seleccionado.")
        elif plan and data.get("message"):
            detail = f"Paquete solicitado • {plan.name}\n{data['message']}"
            if len(detail) > 1400:
                self.add_error("message", "Acorta la descripción para incluir el paquete.")
            else:
                data["message"] = detail
        return data

    service = forms.ModelChoiceField(queryset=Service.objects.filter(visible=True),
                                     label="Servicio", empty_label="Elige un servicio")

    class Meta:
        model = Inquiry
        fields = ("name", "email", "service", "package", "message")
        widgets = {"name": forms.TextInput(attrs={"autocomplete":"name","placeholder":"Tu nombre"}),
                   "email": forms.EmailInput(attrs={"autocomplete":"email","placeholder":"tu@correo.com"}),
                   "message": forms.Textarea(attrs={"rows": 3, "placeholder": "Fecha, lugar y lo que tienes en mente"})}


@login_required
def account(request):
    return redirect("dashboard" if request.user.internal else "portal")


def home(request, form=None, preview_data=None):
    from .editor import DEFAULT, layout
    brand_info = showcase(preview_data)
    brand = brand_info["brand"]
    web = {**DEFAULT, **(preview_data or brand.page)}
    blocks = layout(web,brand_info["gallery"])
    socials = [(k,web[k.lower()]) for k in ("Instagram","Facebook","YouTube","TikTok") if web[k.lower()]]
    services = Service.objects.filter(visible=True).prefetch_related(
        Prefetch("packages", queryset=Package.objects.filter(visible=True).order_by("pk")))
    number = "" if web["no_phone"] else web["phone"] or settings.NEXUS_WHATSAPP
    services = list(services)
    form = form if form is not None else Quote()
    form.fields["service"].choices = [("", "Elige un servicio")] + [(s.pk,s.name) for s in services]
    plans = [(s,p) for s in services for p in s.packages.all()]
    form.fields["package"].choices = [("", "Quiero asesoría")] + [
        (p.pk, f"{s.name} · {p.name}") for s,p in plans]
    if not plans:
        form.fields["package"].widget = forms.HiddenInput()
    poster = brand.share_image or brand.still or static("cine/poster.webp")
    return render(request, "cinema.html", {
        "canonical":request.build_absolute_uri("/"), "social_image":request.build_absolute_uri(poster),
        "form": form, "services": services,
        "wa": number if re.fullmatch(r"[1-9][0-9]{7,14}", number) else "",
        "web":web,"blocks":blocks,"socials":socials,"preview":preview_data is not None,
        "has_menu":web["ai"] or any(b["nav"] for b in blocks),
        "plan_map":{str(p.pk):str(s.pk) for s,p in plans},
        **brand_info,
    })


@require_POST
def quote(request):
    from apps.portfolio.models import Brand
    if Brand.objects.filter(page__contacto_show=False).exists():
        return redirect("/")
    form = Quote(request.POST)
    key = salted_hmac("quotes", request.META.get("REMOTE_ADDR", "")).hexdigest()
    if not cache.add(key, 1, 600) and cache.incr(key) > 8:
        form.add_error(None, "Demasiados intentos. Vuelve a intentarlo en diez minutos.")
    elif form.is_valid():
        form.save()
        messages.success(request, "Recibimos tu solicitud. La revisaremos para preparar tu cotización.")
        return redirect("/#contacto")
    return home(request, form)
