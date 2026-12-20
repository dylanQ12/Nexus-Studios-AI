import uuid
from django import forms
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
from django.core.cache import cache
from django.db import transaction
from django.http import Http404,JsonResponse,HttpResponseBadRequest
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST,require_safe,require_http_methods
from .admin import Batch, ManyFiles
from .models import Asset,Gallery,Presentation
from .studio import studio_only,resized
from .views import render_gallery,serve_file


class Look(forms.ModelForm):
    class Meta:
        model=Presentation
        fields=("palette","watermark")


class Upload(forms.Form):
    photo=Batch(widget=ManyFiles)
    album=forms.CharField(max_length=60,required=False)


@studio_only
@require_POST
def upload(request,pk):
    project=get_object_or_404(Gallery,pk=pk)
    form=Upload(request.POST,request.FILES)
    if len(request.FILES.getlist("photo"))!=1 or not form.is_valid():
        return JsonResponse({"error":" ".join(e for errors in form.errors.values() for e in errors) or "Selecciona un archivo."},status=400)
    original,preview,video,name=form.cleaned_data["photo"][0]
    original.name=name
    item=Asset.objects.create(gallery=project,original=original,preview=preview,video=video,
                              name=name,album=form.cleaned_data["album"])
    return JsonResponse({"id":item.pk})


@sensitive_post_parameters("password")
@studio_only
@require_POST
@transaction.atomic
def manage(request,pk):
    project=get_object_or_404(Gallery.objects.select_for_update(),pk=pk)
    action=request.POST.get("action")
    if action in ("trash","restore","order"):
        ids=request.POST.getlist("assets")
        files=Asset.all_files.filter(gallery=project,removed=action=="restore")
        if not ids or any(not i.isascii() or not i.isdigit() or len(i)>18 for i in ids):
            return HttpResponseBadRequest("Selección no válida.")
        selected=files.filter(pk__in=ids)
        if len(ids)!=selected.count():
            return HttpResponseBadRequest("La selección cambió. Recarga la galería.")
        if action=="order":
            if files.count()!=len(ids):
                return HttpResponseBadRequest("La lista cambió. Recarga la galería.")
            objects=[Asset(pk=int(key),position=n) for n,key in enumerate(ids)]
            files.bulk_update(objects,["position"],batch_size=200)
        elif action=="trash":
            selected.update(removed=True,cover=False)
        else:
            selected.update(removed=False)
    elif action in ("look","create","revoke"):
        prefs,_=Presentation.objects.get_or_create(gallery=project)
        if action=="look":
            form=Look(request.POST,instance=prefs)
            if not form.is_valid():
                return HttpResponseBadRequest("Revisa el estilo y la marca.")
            prefs.save(update_fields=["palette","watermark"])
        else:
            password=request.POST.get("password","")
            if action=="create" and not 12<=len(password.strip())<=128:
                messages.error(request,"Usa una contraseña de 12 a 128 caracteres.")
                return redirect("studio_edit",pk=pk)
            prefs.token=uuid.uuid4() if action=="create" else None
            prefs.password=make_password(password) if prefs.token else ""
            prefs.save(update_fields=["token","password"])
    else:
        return HttpResponseBadRequest()
    messages.success(request,"Cambios guardados.")
    return redirect("studio_edit",pk=pk)


@never_cache
@sensitive_post_parameters("password")
@require_http_methods(["GET","POST"])
def guest(request,token):
    prefs=get_object_or_404(Presentation.objects.select_related("gallery"),token=token)
    project=prefs.gallery
    if project.access_label!="Publicada":
        raise Http404
    key="guest_"+project.pk.hex
    error=""
    if request.method=="POST":
        if request.POST.get("leave"):
            request.session.pop(key,None)
            return redirect("guest",token=token)
        limit="gallery:"+token.hex+":"+request.META.get("REMOTE_ADDR","")
        password=request.POST.get("password","")
        if not cache.add(limit,1,300) and cache.incr(limit)>6:
            return render(request,"guest.html",{"error":"Espera cinco minutos antes de volver a intentar."},status=429)
        if len(password)<=128 and check_password(password,prefs.password):
            request.session.cycle_key()
            request.session[key]=token.hex
            cache.delete(limit)
            return redirect("guest",token=token)
        error="Contraseña incorrecta."
    if request.session.get(key)!=token.hex:
        return render(request,"guest.html",{"error":error})
    return render_gallery(request,Gallery.objects.filter(presentation__token=token),project.pk,guest=True)


@never_cache
@require_safe
def guest_media(request,pk,thumbnail=False):
    item=get_object_or_404(Asset.objects.select_related("gallery__presentation"),pk=pk)
    prefs=getattr(item.gallery,"presentation",None)
    if (not prefs or not prefs.token or item.gallery.access_label!="Publicada"
            or request.session.get("guest_"+item.gallery_id.hex)!=prefs.token.hex):
        raise Http404
    return resized(item) if thumbnail else serve_file(item,request=request)
