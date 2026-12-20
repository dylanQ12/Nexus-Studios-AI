import hashlib
import re
import shutil
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.utils.text import get_valid_filename
from django.views.decorators.http import require_http_methods
from .models import Transfer, Gallery, Asset, Cut
from .studio import studio_only

BLOCK=4*1024**2


def error(message):
    return JsonResponse({"error":message},status=409)


@studio_only
@require_http_methods(["GET","POST"])
def uploads(request,pk):
    gallery=get_object_or_404(Gallery.objects.select_related("client"),pk=pk)
    jobs=Transfer.objects.filter(gallery=gallery,owner=request.user)
    if request.method=="GET":
        usage=Transfer.objects.filter(gallery__client=gallery.client).aggregate(total=Sum("received"))["total"] or 0
        return render(request,"uploads.html",dict(gallery=gallery,usage=usage,
            jobs=jobs.order_by("-updated")[:50],block=BLOCK))
    action=request.POST.get("action")
    if action=="begin":
        name=request.POST.get("name","")
        fingerprint=request.POST.get("fingerprint","")
        album=request.POST.get("album","").strip()
        raw=request.POST.get("size","")
        if (not name.lower().endswith(".mp4") or len(name)>200 or len(album)>60 or
            not re.fullmatch("[0-9a-f]{64}",fingerprint) or not re.fullmatch("[0-9]{1,11}",raw)
            or not 0<int(raw)<=10*1024**3 or "\x00" in album):
            return error("Elige un MP4 de hasta 10 GB.")
        with transaction.atomic():
            Gallery.objects.select_for_update().get(pk=pk)
            job=jobs.filter(fingerprint=fingerprint,size=int(raw),state="upload").first()
            if not job:
                safe=get_valid_filename("f_"+name)[2:]
                job=jobs.create(owner=request.user,gallery=gallery,name=safe,album=album,
                                size=int(raw),fingerprint=fingerprint)
            return JsonResponse({"id":job.pk,"received":job.received})
    key=request.POST.get("id","").replace("-","")
    if not re.fullmatch("[a-f0-9]{32}",key):
        return error("Carga no válida.")
    with transaction.atomic():
        job=get_object_or_404(jobs.select_for_update(),pk=key)
        folder=job.folder
        if action=="chunk" and job.state=="upload":
            part=request.FILES.get("part")
            if not part or part.size!=min(BLOCK,job.size-job.received) or request.POST.get("offset")!=str(job.received):
                return error("El avance cambió. Vuelve a seleccionar el mismo archivo.")
            folder.mkdir(parents=True,exist_ok=True)
            path=folder/"source.mp4"
            with path.open("r+b" if path.exists() else "wb") as out:
                if out.seek(0,2)<job.received:
                    return error("Faltan datos. Descarta esta carga y vuelve a iniciarla.")
                out.seek(job.received)
                for chunk in part.chunks():
                    out.write(chunk)
                out.truncate()
            job.received+=part.size
            if job.received==job.size:
                job.state="queued"
            job.save()
            return JsonResponse({"received":job.received})
        if action=="discard" and job.state in ("upload","failed"):
            job.delete()
            transaction.on_commit(lambda:shutil.rmtree(folder,ignore_errors=True))
        elif action=="retry" and job.state=="failed":
            job.state="queued"
            job.save()
        elif action=="publish" and job.state=="ready":
            if not all((folder/f).is_file() for f in ("source.mp4","web.mp4","poster.webp")):
                return error("Faltan archivos de la entrega.")
            base=folder.relative_to(settings.MEDIA_ROOT).as_posix()
            job.asset=Asset.objects.create(gallery=gallery,video=True,name=job.name,album=job.album,
                 original=base+"/source.mp4",preview=base+"/web.mp4")
            Cut.objects.create(asset=job.asset,number=1,name=job.name,original=job.asset.original.name,
                 source=job.asset.preview.name,poster=base+"/poster.webp")
            job.state="published"
            job.save()
        else:
            return error("Estado cambiado. Actualiza la página.")
    return redirect("uploads",pk=pk)


def fingerprint(path):
    digest=hashlib.sha256()
    with path.open("rb") as f:
        while block:=f.read(BLOCK):
            digest.update(hashlib.sha256(block).digest())
    return digest.hexdigest()
