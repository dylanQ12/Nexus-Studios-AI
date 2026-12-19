import tempfile
import zipfile
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import Gallery, Asset


def client_only(view):
    @never_cache
    @login_required
    @wraps(view)
    def allowed(request, *args, **kwargs):
        if request.user.internal:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return allowed


@client_only
def portal(request):
    projects = Gallery.available(request.user).annotate(total=Count("assets")).prefetch_related(
        Prefetch("assets", queryset=Asset.objects.filter(video=False).order_by("-cover","pk")[:1], to_attr="covers"))
    return render(request, "portal.html", {"projects": projects})


@client_only
def gallery(request, pk):
    project = get_object_or_404(Gallery.available(request.user).select_related("production"), pk=pk)
    items = list(project.assets.all())
    photos = [item for item in items if not item.video]
    cover = next((item for item in photos if item.cover), photos[0] if photos else None)
    return render(request, "portal.html", {
        "project":project, "items":items, "cover":cover, "stages":Gallery.Stage.choices,
        "current":Gallery.Stage.values.index(project.stage), "photos":len(photos),
    })


def owned(request, pk):
    return get_object_or_404(Asset.objects.select_related("gallery"),
                             gallery__in=Gallery.available(request.user), pk=pk)


@client_only
def content(request, pk, download=False):
    item = owned(request, pk)
    if download and not item.gallery.download:
        raise PermissionDenied
    target = item.original if download else item.preview
    try:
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
    item.favorite = request.POST.get("set") == "1"
    item.save(update_fields=["favorite"])
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"favorite":item.favorite})
    return redirect(item.gallery)


@client_only
def archive(request, pk):
    project = get_object_or_404(Gallery.available(request.user), pk=pk)
    if not project.download:
        raise PermissionDenied
    items = project.assets.all()
    if request.GET.get("favoritas") == "1":
        items = items.filter(favorite=True)
    if not items.exists():
        raise Http404
    stream = tempfile.TemporaryFile()
    try:
        with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as out:
            for item in items.iterator():
                out.write(item.original.path, arcname=f"{item.pk:04}_{item.name}")
        stream.seek(0)
        return FileResponse(stream, as_attachment=True, filename=f"Nexus-{project.id.hex[:8]}.zip")
    except Exception:
        stream.close()
        raise
