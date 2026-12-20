from functools import wraps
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
from .admin import GalleryForm
from .models import Gallery, Asset
from .views import client_only, owned, render_gallery, serve_file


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
    batch_album = forms.CharField(label="Álbum del nuevo lote",max_length=60,required=False,
                                  help_text="Por ejemplo, Ceremonia. Vacío deja el lote sin clasificar.")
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
    projects = Gallery.objects.select_related("client","selection").annotate(
        total=Count("assets",filter=Q(assets__removed=False)), selected=Count("assets",filter=Q(assets__favorite=True,assets__removed=False)))
    if query:
        projects = projects.filter(Q(title__icontains=query)|Q(client__username__icontains=query))
    if request.GET.get("selecciones")=="nuevas":
        projects=projects.filter(selection__submitted__isnull=False,selection__reviewed=False)
    return render(request, "studio.html", {"projects":projects, "query":query})


@studio_only
def edit(request, pk=None):
    gallery = get_object_or_404(Gallery, pk=pk) if pk else None
    form = Editor(request.POST if request.method=="POST" else None,request.FILES if request.method=="POST" else None,instance=gallery,initial={"client":request.GET.get("cliente")} if not gallery else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            gallery = form.save()
            for original, preview, video, name in form.cleaned_data["batch"]:
                original.name = name
                Asset.objects.create(gallery=gallery, original=original, preview=preview,
                                     video=video, name=name,album=form.cleaned_data["batch_album"])
        messages.success(request, "Galería guardada.")
        return redirect("studio_edit",pk=gallery.pk)
    from .premium import Look
    from django.urls import reverse
    prefs=getattr(gallery,"presentation",None)
    link=request.build_absolute_uri(reverse("guest",args=[prefs.token])) if prefs and prefs.token else ""
    return render(request,"studio.html",{"form":form,"project":gallery,"look":Look(instance=prefs),
        "link":link,"stats":prefs,"trash":Asset.all_files.filter(gallery=gallery,removed=True) if gallery else []})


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
    from .proofs import proof
    return proof(asset,small=True)


@client_only
@require_safe
def thumb(request,pk):
    return resized(owned(request,pk))


@studio_only
@require_safe
def studio_thumb(request,pk):
    return resized(get_object_or_404(Asset.objects.select_related("gallery__presentation"),pk=pk))

@studio_only
@require_safe
def review(request,pk):
    return render_gallery(request,Gallery.objects.all(),pk,review=True)


@studio_only
@require_safe
def media(request,pk):
    return serve_file(get_object_or_404(Asset.objects.select_related("gallery__presentation"),pk=pk),request=request)


class AlbumForm(forms.Form):
    album=forms.CharField(required=False,max_length=60)
    assets=forms.ModelMultipleChoiceField(queryset=Asset.objects.none())


@studio_only
@require_POST
def assign_album(request,pk):
    project=get_object_or_404(Gallery,pk=pk)
    form=AlbumForm(request.POST)
    form.fields["assets"].queryset=project.assets.all()
    if "album" not in request.POST or not form.is_valid():
        messages.error(request,"Selecciona archivos de esta galería y revisa el nombre del álbum.")
    else:
        count=form.cleaned_data["assets"].update(album=form.cleaned_data["album"])
        messages.success(request,f"Archivos organizados · {count}")
    return redirect("studio_edit",pk=pk)
