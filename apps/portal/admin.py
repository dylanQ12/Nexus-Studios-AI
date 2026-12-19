from pathlib import Path
from django import forms
from django.contrib import admin
from django.utils.html import format_html
from django.utils.text import get_valid_filename
from PIL import Image
from apps.portfolio.admin import photo, film
from .models import Gallery, Asset


class ManyFiles(forms.ClearableFileInput):
    allow_multiple_selected = True


class Batch(forms.FileField):
    def clean(self, data, initial=None):
        if not data:
            return []
        if len(data)>25 or sum(f.size for f in data)>150*1024**2:
            raise forms.ValidationError("Sube hasta 25 archivos y 150 MB por lote.")
        result = []
        for file in data:
            file = super().clean(file)
            video = Path(file.name).suffix.lower()==".mp4"
            preview = film(file) if video else photo(file)
            if not video:
                file.seek(0)
                with Image.open(file) as im:
                    suffix = {"JPEG":".jpg","PNG":".png","WEBP":".webp"}[im.format]
            else:
                suffix = ".mp4"
            file.seek(0)
            stem = get_valid_filename("f_"+Path(file.name).stem)[:180]
            result.append((file, preview, video, stem[2:]+suffix))
        return result


class GalleryForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        if data.get("date") and data.get("due") and data["due"] < data["date"]:
            self.add_error("due", "La entrega debe ser el día del evento o después.")
        return data

    batch = Batch(required=False, widget=ManyFiles, label="Añadir fotos o videos",
                  help_text="Hasta 25 por lote, 150 MB en total. Guarda y continúa para añadir otro lote.")

    class Meta:
        model = Gallery
        fields = "__all__"


class Files(admin.TabularInline):
    model = Asset
    fields = readonly_fields = ("name", "video", "favorite")
    extra = 0

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Gallery)
class Delivery(admin.ModelAdmin):
    form = GalleryForm
    list_display = ("title","client","stage","due","visible","download","expires")
    list_filter = ("stage","visible","download")
    search_fields = ("title","client__username")
    inlines = [Files]
    view_on_site = False

    def get_readonly_fields(self, request, obj=None):
        return ("client","link") if obj else ()

    @admin.display(description="Enlace del cliente")
    def link(self, obj):
        return format_html('<a href="{}">Copiar con clic derecho · requiere la cuenta asignada</a>',
                           obj.get_absolute_url())

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        for original, preview, video, name in form.cleaned_data["batch"]:
            original.name = name
            Asset.objects.create(gallery=form.instance, original=original, preview=preview,
                                 name=name, video=video)
