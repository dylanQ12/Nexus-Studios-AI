from functools import wraps
from pathlib import Path
from tempfile import NamedTemporaryFile
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from PIL import Image
from .admin import GalleryForm
from .models import Gallery, Asset
from .views import client_only, owned


def studio_only(view):
    @never_cache
    @login_required
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return guarded


class Editor(GalleryForm):
    class Meta(GalleryForm.Meta):
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}),
            "due": forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}),
            "expires": forms.DateTimeInput(format="%Y-%m-%dT%H:%M",attrs={"type":"datetime-local"}),
            "note": forms.Textarea(attrs={"rows":3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance._state.adding:
            self.fields.pop("client")


@studio_only
def index(request):
    query = request.GET.get("q","").strip()[:100]
    projects = Gallery.objects.select_related("client").annotate(
        total=Count("assets"), selected=Count("assets",filter=Q(assets__favorite=True)))
    if query:
        projects = projects.filter(Q(title__icontains=query)|Q(client__username__icontains=query))
    return render(request, "studio.html", {"projects":projects, "query":query})


@studio_only
def edit(request, pk=None):
    gallery = get_object_or_404(Gallery, pk=pk) if pk else None
    form = Editor(request.POST if request.method=="POST" else None,request.FILES,instance=gallery,initial={"client":request.GET.get("cliente")} if not gallery else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            gallery = form.save()
            for original, preview, video, name in form.cleaned_data["batch"]:
                original.name = name
                Asset.objects.create(gallery=gallery, original=original, preview=preview,
                                     video=video, name=name)
        messages.success(request, "Galería guardada.")
        return redirect("studio_edit",pk=gallery.pk)
    return render(request, "studio.html", {"form":form,"project":gallery})


@studio_only
@require_POST
def set_cover(request, pk, item):
    with transaction.atomic():
        project = get_object_or_404(Gallery.objects.select_for_update(),pk=pk)
        photo = get_object_or_404(project.assets, pk=item,video=False)
        project.assets.filter(cover=True).update(cover=False)
        photo.cover=True
        photo.save(update_fields=["cover"])
    messages.success(request,"Portada actualizada.")
    return redirect("studio_edit",pk=pk)


def resized(asset):
    if asset.video:
        raise Http404
    source = Path(asset.preview.path)
    target = source.with_suffix(".thumb.webp")
    if not source.exists():
        raise Http404
    if not target.exists():
        with Image.open(source) as im:
            im.thumbnail((880,880),Image.Resampling.LANCZOS)
            with NamedTemporaryFile(dir=source.parent,delete=False) as tmp:
                im.save(tmp,"WEBP",quality=84)
            path=Path(tmp.name)
            try:
                if not target.exists():
                    path.replace(target)
            finally:
                path.unlink(missing_ok=True)
    return FileResponse(target.open("rb"),content_type="image/webp")


@client_only
@require_safe
def thumb(request,pk):
    return resized(owned(request,pk))


@studio_only
@require_safe
def studio_thumb(request,pk):
    return resized(get_object_or_404(Asset,pk=pk))
