from datetime import timedelta
from django.conf import settings
from urllib.parse import urlsplit
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.core.cache import cache
from django.dispatch import receiver
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.crypto import salted_hmac
from .models import Factor,Device,Audit


@receiver(user_logged_in)
def reset(sender,request,user,**kwargs):
    if request:
        for key in ("nx_device","nx_verified","nx_setup","nx_pending"):
            request.session.pop(key,None)
        v=Factor.objects.filter(owner=user).values_list("version",flat=True).first()
        if v:
            request.session["nx_pending"]=str(v)


@receiver(user_logged_out)
def closed(sender,request,user,**kwargs):
    if request and user and request.session.get("nx_device"):
        Device.objects.filter(pk=request.session["nx_device"],owner=user).update(revoked=True)
        Audit.objects.create(owner=user,event="Sesión cerrada")


def browser(request):
    ua=request.META.get("HTTP_USER_AGENT","")
    name=next((s for k,s in [("OPR/","Opera"),("Edg/","Edge"),("Firefox","Firefox"),("Chrome","Chrome"),("Safari","Safari")] if k in ua),"Navegador")
    os=next((s for s in ["Windows","Android","iPhone","iPad","Macintosh","Linux"] if s in ua),"Otro sistema")
    return f"{name} · {os}"


class Guard:
    def __init__(self,get_response):
        self.get_response=get_response

    def __call__(self,request):
        if request.path_info=="/admin/login/" and request.method=="POST":
            key=salted_hmac("admin-login",request.META.get("REMOTE_ADDR","")).hexdigest()
            if not cache.add(key,1,300) and cache.incr(key)>15:
                return HttpResponse("Espera cinco minutos.",status=429)
        private=request.user.is_authenticated
        if private:
            result=self.check(request)
            if result is not None:
                add_never_cache_headers(result)
                return result
        response=self.get_response(request)
        if private or request.path_info.startswith(("/acceso/","/admin/","/google/","/seguridad/")):
            add_never_cache_headers(response)
        response["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
        response["Referrer-Policy"]="same-origin"
        media = ""
        if settings.MEDIA_CDN_URL and request.path_info in ("/","/cotizar/"):
            media = " https://" + urlsplit(settings.MEDIA_CDN_URL).netloc
        response["Content-Security-Policy"]=(
            "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
            f"img-src 'self' data: blob:; media-src 'self' blob:{media}; style-src 'self' 'unsafe-inline'; "
            "form-action 'self' https://accounts.google.com")
        return response

    def check(self,request):
        now=timezone.now()
        session=request.session
        uid=request.user.pk
        key=session.get("nx_device")
        if key:
            device=(Device.objects.filter(pk=key,owner_id=uid,revoked=False,expires__gt=now)
                    .values_list("seen","owner__factor__version").first())
            if not device:
                logout(request)
                return redirect("login")
            seen,version=device
            if seen < now-timedelta(minutes=2):
                Device.objects.filter(pk=key).update(seen=now,expires=session.get_expiry_date())
        else:
            version=Factor.objects.filter(owner_id=uid).values_list("version",flat=True).first()
        if session.get("nx_pending") and str(version)!=session["nx_pending"]:
            logout(request)
            return redirect("login")
        if session.get("nx_verified") and str(version)!=session["nx_verified"]:
            logout(request)
            return redirect("login")
        if version and session.get("nx_verified")!=str(version):
            if request.path_info not in ("/seguridad/verificar/","/salir/"):
                return redirect("verify")
            return
        if not key:
            device=Device.objects.create(owner_id=uid,label=browser(request),seen=now,expires=session.get_expiry_date())
            session["nx_device"]=str(device.pk)
            Audit.objects.create(owner_id=uid,event="Acceso · "+device.label)
