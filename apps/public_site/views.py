from apps.portfolio.views import showcase
import re
from django import forms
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
    service = forms.ModelChoiceField(queryset=Service.objects.filter(visible=True),
                                     label="Servicio", empty_label="Elige un servicio")

    class Meta:
        model = Inquiry
        fields = ("name", "email", "service", "message")
        widgets = {"message": forms.Textarea(attrs={"rows": 3, "placeholder": "Fecha, lugar y lo que tienes en mente"})}


@login_required
def account(request):
    return redirect("dashboard" if request.user.internal else "portal")


def home(request, form=None):
    services = Service.objects.filter(visible=True).prefetch_related(
        Prefetch("packages", queryset=Package.objects.filter(visible=True).order_by("pk")))
    number = settings.NEXUS_WHATSAPP
    return render(request, "cinema.html", {
        "form": form if form is not None else Quote(), "services": services,
        "wa": number if re.fullmatch(r"[1-9][0-9]{7,14}", number) else "",
        **showcase(),
    })


@require_POST
def quote(request):
    form = Quote(request.POST)
    key = salted_hmac("quotes", request.META.get("REMOTE_ADDR", "")).hexdigest()
    if not cache.add(key, 1, 600) and cache.incr(key) > 8:
        form.add_error(None, "Demasiados intentos. Vuelve a intentarlo en diez minutos.")
    elif form.is_valid():
        form.save()
        messages.success(request, "Recibimos tu solicitud. La revisaremos para preparar tu cotización.")
        return redirect("/#contacto")
    return home(request, form)
