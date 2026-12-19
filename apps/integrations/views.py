import secrets
import time
from functools import wraps
import httpx
from cryptography.fernet import InvalidToken
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ImproperlyConfigured
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_GET
from apps.portal.models import Gallery
from .models import Connection, Link
from . import google

FAIL = (httpx.HTTPError, ImproperlyConfigured, InvalidToken, ValueError, KeyError, IndexError, TypeError, OverflowError)


def private(fn):
    @never_cache
    @login_required
    @wraps(fn)
    def wrapper(request,*args,**kwargs):
        if request.user.internal and not request.user.manager:
            raise PermissionDenied
        return fn(request,*args,**kwargs)
    return wrapper


def projects(user):
    return Gallery.objects.all() if user.manager else Gallery.available(user)


@private
@require_GET
def page(request):
    conn = Connection.objects.filter(owner=request.user).first()
    try:
        google.config()
        configured = True
    except FAIL:
        configured = False
    rows = list(projects(request.user))
    links = {l.project_id:l for l in Link.objects.filter(connection=conn)} if conn else {}
    for g in rows:
        g.google = links.get(g.pk)
    return render(request,"google.html",dict(conn=conn,configured=configured,rows=rows,
                                               callback=google.callback()))


@private
@require_POST
def connect(request):
    if Connection.objects.filter(owner=request.user).exists():
        return redirect("google")
    scopes = [google.AGENDA] if request.POST.get("agenda") else []
    if request.POST.get("drive"):
        if not request.user.manager:
            raise PermissionDenied
        scopes.append(google.DRIVE)
    if not scopes:
        messages.error(request,"Selecciona al menos un servicio.")
        return redirect("google")
    try:
        return redirect(google.start(request,scopes))
    except FAIL:
        messages.error(request,"Falta completar la configuración en el servidor.")
        return redirect("google")


@private
@require_GET
def callback(request):
    flow = request.session.pop("google_flow",None)
    state = request.GET.get("state","")
    if (not flow or flow["user"]!=request.user.pk or flow["expires"]<time.time()
            or not state.isascii() or not secrets.compare_digest(flow["state"],state)
            or (google.DRIVE in flow["scopes"] and not request.user.manager)):
        raise PermissionDenied
    try:
        values = google.exchange(request.GET["code"],flow)
        Connection.objects.get_or_create(owner=request.user,defaults=values)
        messages.success(request,"Conexión guardada. Elige qué enviar.")
    except FAIL:
        messages.error(request,"No se completó el permiso. Comprueba la cuenta y vuelve a conectar.")
    response=redirect("google")
    response["Referrer-Policy"]="no-referrer"
    return response


@private
@require_POST
@transaction.atomic
def send(request,pk,kind):
    conn = get_object_or_404(Connection.objects.select_for_update(),owner=request.user)
    g = get_object_or_404(projects(request.user),pk=pk)
    if kind=="folder":
        if not request.user.manager or not conn.drive:
            raise PermissionDenied
    elif kind not in ("event","delivery") or not conn.agenda:
        raise PermissionDenied
    date = g.date if kind=="event" else g.due
    if kind!="folder" and not date:
        messages.error(request,"Falta la fecha en el proyecto.")
        return redirect("google")
    link,_ = Link.objects.get_or_create(connection=conn,project=g)
    try:
        token=google.refresh(conn)
        if kind=="folder":
            if not link.ready:
                google.folder(token,link)
            messages.success(request,"Carpeta disponible en Drive.")
        else:
            google.schedule(token,conn,link,kind,date)
            messages.success(request,"Fecha guardada en tu calendario Nexus Studios.")
    except FAIL:
        messages.error(request,"No se confirmó la operación. Comprueba los permisos de Google y vuelve a intentarlo.")
    return redirect("google")


@private
@require_POST
@transaction.atomic
def disconnect(request):
    request.session.pop("google_flow",None)
    conn=Connection.objects.select_for_update().filter(owner=request.user).first()
    if conn:
        try:
            google.revoke(conn)
            messages.success(request,"Conexión revocada. Los elementos creados permanecen en Google.")
        except FAIL:
            messages.warning(request,"Se quitó el acceso local. Revoca también el permiso en tu cuenta de Google.")
        conn.delete()
    return redirect("google")
