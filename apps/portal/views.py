import tempfile
import zipfile
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from django.http import HttpResponseBadRequest
from .models import Gallery, Asset, Presentation
from .proofs import proof


def count(project,field):
    counters=Presentation.objects.filter(gallery=project)
    if not counters.update(**{field:F(field)+1}):
        _,created=Presentation.objects.get_or_create(gallery=project,defaults={field:1})
        if not created:
            counters.update(**{field:F(field)+1})


def client_only(view):
    @never_cache
    @login_required
    @wraps(view)
    def allowed(request, *args, **kwargs):
        if request.user.internal:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return allowed


@never_cache
@login_required
@require_safe
def gallery(request, pk):
    if request.user.is_superuser:
        return redirect("studio_view",pk=pk)
    if request.user.internal:
        raise PermissionDenied
    return render_gallery(request,Gallery.available(request.user),pk)


def render_gallery(request, queryset, pk, review=False,guest=False):
    project = get_object_or_404(queryset.select_related("production","presentation","selection"), pk=pk)
    if not review and request.method=="GET":
        count(project,"guests" if guest else "views")
    items = list(project.assets.all())
    if guest:
        for n,item in enumerate(items,1):
            item.name=("Video " if item.video else "Foto ")+str(n)
            item.favorite=False
    photos = [item for item in items if not item.video]
    cover = next((item for item in photos if item.cover), photos[0] if photos else None)
    return render(request, "portal.html", {
        "guest":guest,"review":review, "can_download":project.download and not (review or guest),
        "media_url":"studio_media" if review else "guest_media" if guest else "preview",
        "thumb_url":"studio_thumb" if review else "guest_thumb" if guest else "thumb",
        "albums":list(dict.fromkeys(it.album for it in items if it.album)),
        "project":project, "items":items, "cover":cover, "stages":Gallery.Stage.choices,
        "current":Gallery.Stage.values.index(project.stage), "photos":len(photos),
    })


def owned(request, pk):
    return get_object_or_404(Asset.objects.select_related("gallery__presentation"),
                             gallery__in=Gallery.available(request.user), pk=pk)


@client_only
@require_safe
def content(request, pk, download=False):
    item = owned(request, pk)
    if download and not item.gallery.download:
        raise PermissionDenied
    response=serve_file(item,download,request)
    if download and request.method=="GET":
        count(item.gallery,"downloads")
        if item.video:
            from .models import Cut
            Cut.objects.filter(asset=item,original=item.original.name).update(downloads=F("downloads")+1)
    return response


def serve_file(item,download=False,request=None):
    target = item.original if download else item.preview
    try:
        if item.video and not download and request is not None:
            from .stream import movie
            return movie(request,target)
        if not download and not item.video:
            return proof(item)
        return FileResponse(target.open("rb"), as_attachment=download,
                            filename=item.name if download else "",
                            content_type="application/octet-stream" if download else (
                                "video/mp4" if item.video else "image/webp"))
    except FileNotFoundError:
        raise Http404


@client_only
@require_POST
def favorite(request, pk):
    item = owned(request, pk)
    if request.POST.get("set") not in ("0","1"):
        return HttpResponseBadRequest("Selección no válida.")
    item.favorite = request.POST.get("set") == "1"
    item.save(update_fields=["favorite"])
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"favorite":item.favorite})
    return redirect(item.gallery)


@client_only
@require_safe
def archive(request, pk):
    project = get_object_or_404(Gallery.available(request.user), pk=pk)
    if not project.download:
        raise PermissionDenied
    items = project.assets.all()
    if request.GET.get("favoritas") == "1":
        items = items.filter(favorite=True)
    if "album" in request.GET:
        items = items.filter(album=request.GET["album"])
    if not items.exists():
        raise Http404
    stream = tempfile.TemporaryFile()
    try:
        with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as out:
            for item in items.iterator():
                out.write(item.original.path, arcname=f"{item.pk:04}_{item.name}")
        stream.seek(0)
        if request.method=="GET":
            count(project,"downloads")
        return FileResponse(stream, as_attachment=True, filename=f"Nexus-{project.id.hex[:8]}.zip")
    except FileNotFoundError:
        stream.close()
        raise Http404
    except Exception:
        stream.close()
        raise
