import json
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from .models import Gallery, Selection
from .studio import studio_only
from .views import client_only


def stale():
    return HttpResponse("La selección cambió. Recarga la página antes de continuar.", status=409)


def photos(gallery):
    return gallery.assets.filter(video=False).only("name","favorite","album","pk")


@studio_only
@require_http_methods(["GET","POST"])
def manage(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            gallery = get_object_or_404(Gallery.objects.select_for_update(), pk=pk)
            state = Selection.objects.filter(gallery=gallery).first()
            if request.POST.get("version") != str(state.revision if state else 0):
                return stale()
            action = request.POST.get("action")
            if action == "limit" and not (state and state.submitted):
                raw = request.POST.get("limit", "")
                if not (raw.isascii() and raw.isdigit() and len(raw)<=5 and 1<=int(raw)<=10000):
                    return HttpResponseBadRequest("Elige entre 1 y 10 000 fotos.")
                if state and int(raw)<len(state.picks):
                    return HttpResponseBadRequest("El límite es inferior al borrador actual.")
                if not state:
                    state = Selection(gallery=gallery, revision=0)
                state.limit = int(raw)
            elif state and state.submitted and action in ("review","reopen"):
                state.reviewed = action=="review"
                if action=="reopen":
                    state.submitted = None
            else:
                return stale()
            state.revision += 1
            state.save()
        return redirect("manage_selection", pk=pk)
    gallery = get_object_or_404(Gallery.objects.select_related("selection"),pk=pk)
    state = getattr(gallery,"selection",None)
    if "txt" in request.GET:
        if not state or not state.submitted:
            raise Http404
        names = [row["name"].replace("\n"," ").replace("\r"," ") for row in state.picks]
        response = HttpResponse("\r\n".join(names),content_type="text/plain; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="Nexus-{pk}.txt"'
        return response
    rows = []
    if state and state.submitted:
        ids = set(photos(gallery).values_list("pk",flat=True))
        rows = [dict(row,available=row["id"] in ids) for row in state.picks]
    return render(request,"selection.html",dict(studio=True,gallery=gallery,state=state,rows=rows))


@client_only
@require_http_methods(["GET","POST"])
def choose(request,pk):
    if request.method=="POST":
        with transaction.atomic():
            gallery = get_object_or_404(Gallery.available(request.user).select_for_update(),pk=pk)
            state = get_object_or_404(Selection,gallery=gallery)
            if state.submitted or request.POST.get("version")!=str(state.revision):
                return stale()
            action = request.POST.get("action")
            try:
                data = json.loads(request.POST.get("picks",""))
            except (ValueError,RecursionError):
                return HttpResponseBadRequest("Selección inválida.")
            if (not isinstance(data,list) or len(data)>state.limit or action not in ("draft","submit")
                    or (action=="submit" and not data)):
                return HttpResponseBadRequest("Verifica la cantidad de fotos.")
            available = {item.pk:item for item in photos(gallery).select_for_update()}
            seen = set()
            rows = []
            for row in data:
                if not isinstance(row,dict):
                    return HttpResponseBadRequest()
                key, note = row.get("id"), row.get("note","")
                if (type(key) is not int or key in seen or key not in available
                        or not isinstance(note,str) or len(note)>400 or "\x00" in note):
                    return HttpResponseBadRequest("Revisa la foto y su comentario.")
                seen.add(key)
                rows.append(dict(id=key,name=available[key].name,note=note.strip()))
            state.picks = rows
            state.revision += 1
            if action=="submit":
                state.submitted = timezone.now()
            state.save()
        return redirect(reverse("choose",args=[pk])+"?guardado=1")
    gallery = get_object_or_404(Gallery.available(request.user).select_related("selection"),pk=pk)
    state = getattr(gallery,"selection",None)
    if not state:
        raise Http404
    saved = {row["id"]:row for row in state.picks}
    items = list(photos(gallery))
    ids = {item.pk for item in items}
    if state.submitted:
        rows = [dict(row,available=row["id"] in ids) for row in state.picks]
    else:
        rows = [dict(id=i.pk,name=i.name,note=saved.get(i.pk,{}).get("note",""),
                     chosen=i.pk in saved,favorite=i.favorite,album=i.album) for i in items]
    return render(request,"selection.html",dict(gallery=gallery,state=state,rows=rows,
        missing=bool(saved.keys()-ids),saved="guardado" in request.GET))
