import base64
import hashlib
import secrets
import time
from io import BytesIO

import pyotp
import qrcode
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST
from .models import Audit, Device, Factor


def cipher():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("nexus-totp:"+settings.SECRET_KEY).encode()).digest()))


def digest(code):
    return salted_hmac("nexus-backup",code,algorithm="sha256").hexdigest()


def limited(user):
    key=f"nx8:{user.pk}"
    return not cache.add(key,1,300) and cache.incr(key)>8


def step_for(secret,code):
    if len(code)==6 and code.isascii() and code.isdigit():
        now=int(time.time())//30
        otp=pyotp.TOTP(secret)
        for step in (now,now-1,now+1):
            if secrets.compare_digest(otp.at(step*30),code):
                return step
    return -1


def consume(factor,code):
    if not code.isascii() or len(code)>32:
        return False
    backup=digest(code.lower())
    if backup in factor.recovery:
        factor.recovery.remove(backup)
    else:
        step=step_for(cipher().decrypt(bytes(factor.secret)).decode(),code)
        if step<=factor.last_step:
            return False
        factor.last_step=step
    factor.save(update_fields=["last_step","recovery"])
    return True


@login_required
@sensitive_post_parameters()
@transaction.atomic
def verify(request):
    factor=Factor.objects.select_for_update().filter(owner=request.user).first()
    if not factor or request.session.get("nx_verified")==str(factor.version):
        return redirect("account")
    error=""
    if request.method=="POST":
        if limited(request.user):
            error="Espera cinco minutos antes de reintentar."
        elif consume(factor,request.POST.get("code","").strip()):
            request.session.cycle_key()
            request.session.pop("nx_pending",None)
            request.session["nx_verified"]=str(factor.version)
            cache.delete(f"nx8:{request.user.pk}")
            return redirect("account")
        else:
            error="Código incorrecto o ya utilizado."
            Audit.objects.create(owner=request.user,event="Verificación fallida")
    return render(request,"security.html",dict(challenge=True,error=error))


@login_required
@sensitive_post_parameters()
@transaction.atomic
def panel(request):
    user=request.user
    factor=Factor.objects.select_for_update().filter(owner=user).first()
    error=""
    setup=request.session.get("nx_setup")
    if setup and (setup["expires"]<time.time() or setup["owner"]!=user.pk or factor):
        request.session.pop("nx_setup",None)
        setup=None
    if request.method=="POST":
        action=request.POST.get("action")
        code=request.POST.get("code","").strip()
        if limited(user):
            error="Espera cinco minutos antes de reintentar."
        elif action=="begin" and not factor and user.check_password(request.POST.get("password","")):
            request.session["nx_setup"]=dict(owner=user.pk,expires=time.time()+600,
                value=cipher().encrypt(pyotp.random_base32().encode()).decode())
            return redirect("security")
        elif action=="enable" and setup:
            secret=cipher().decrypt(setup["value"].encode()).decode()
            step=step_for(secret,code)
            if step>=0:
                codes=[secrets.token_hex(8) for _ in range(8)]
                obj,created=Factor.objects.get_or_create(owner=user,defaults=dict(
                    secret=setup["value"].encode(),last_step=step,recovery=[digest(c) for c in codes]))
                if not created:
                    return redirect("verify")
                request.session.pop("nx_setup",None)
                request.session.cycle_key()
                request.session["nx_verified"]=str(obj.version)
                Device.objects.filter(owner=user).exclude(pk=request.session["nx_device"]).update(revoked=True)
                Audit.objects.create(owner=user,event="Verificación en dos pasos activada")
                cache.delete(f"nx8:{user.pk}")
                return render(request,"security.html",dict(codes=codes))
            error="Código incorrecto. Comprueba la hora del teléfono."
        elif action=="disable" and factor and user.check_password(request.POST.get("password","")) and consume(factor,code):
            factor.delete()
            request.session.pop("nx_verified",None)
            request.session.cycle_key()
            Audit.objects.create(owner=user,event="Verificación en dos pasos desactivada")
            return redirect("security")
        else:
            error="Revisa los datos o vuelve a iniciar la configuración."
    ctx=dict(factor=factor,error=error,current=request.session["nx_device"],
        devices=Device.objects.filter(owner=user,revoked=False,expires__gt=timezone.now()).order_by("-seen"),
        events=Audit.objects.filter(owner=user).order_by("-pk")[:8])
    if setup:
        secret=cipher().decrypt(setup["value"].encode()).decode()
        uri=pyotp.TOTP(secret).provisioning_uri(name=user.username,issuer_name="Nexus Studios")
        buf=BytesIO()
        qrcode.make(uri).save(buf,format="PNG")
        ctx.update(qr=base64.b64encode(buf.getvalue()).decode(),key=secret)
    return render(request,"security.html",ctx)


@login_required
@require_POST
def revoke(request,pk):
    device=get_object_or_404(Device,owner=request.user,pk=pk)
    if str(pk)==request.session.get("nx_device"):
        logout(request)
        return redirect("login")
    device.revoked=True
    device.save(update_fields=["revoked"])
    Audit.objects.create(owner=request.user,event="Sesión remota cerrada")
    return redirect("security")
