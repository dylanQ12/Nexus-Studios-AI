from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
from django import forms
from django.contrib.admin.widgets import AdminFileWidget
from django.contrib import admin
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, ImageOps
import imageio_ffmpeg

from .models import Brand, Category, Project


def photo(file):
    if not isinstance(file, UploadedFile):
        return file
    if file.size > 16 * 1024**2:
        raise forms.ValidationError("La imagen supera 16 MB.")
    try:
        with Image.open(file, formats=["JPEG","PNG","WEBP"]) as im:
            if im.width * im.height > 40000000 or getattr(im, "is_animated", False):
                raise forms.ValidationError("Usa una foto fija de hasta 40 megapíxeles.")
            image = ImageOps.exif_transpose(im)
            image.thumbnail((2560,2560), Image.Resampling.LANCZOS)
            out = BytesIO()
            image.save(out, "WEBP", quality=92, method=4, exif=b"")
            return ContentFile(out.getvalue(), name="cover.webp")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise forms.ValidationError("Imagen no válida. Usa JPG, PNG o WebP.") from exc


def film(file):
    if not isinstance(file, UploadedFile):
        return file
    if file.size > 100 * 1024**2 or Path(file.name).suffix.lower() != ".mp4":
        raise forms.ValidationError("Usa un MP4 de hasta 100 MB.")
    with tempfile.TemporaryDirectory() as folder:
        src, dst = Path(folder)/"input.mp4", Path(folder)/"web.mp4"
        with src.open("wb") as target:
            for chunk in file.chunks():
                target.write(chunk)
        try:
            result = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin","-hide_banner",
                "-protocol_whitelist","file","-f","mov","-i",str(src),"-map","0:v:0","-map","0:a:0?",
                "-map_metadata","-1","-map_chapters","-1","-c:v","copy","-c:a","aac",
                "-movflags","+faststart",str(dst)], stderr=subprocess.PIPE, timeout=75, check=True)
            if b"Video: h264" not in result.stderr.split(b"Stream mapping:")[0] or dst.stat().st_size < 500:
                raise ValueError
            return ContentFile(dst.read_bytes(), name="video.mp4")
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            raise forms.ValidationError("No se pudo preparar el video. Exporta como MP4 H.264.") from exc


class PortfolioWidget(AdminFileWidget):
    template_name = "portfolio_file.html"


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        widgets = {key: PortfolioWidget for key in ['cover', 'clip']}
        fields = "__all__"

    def clean_cover(self):
        return photo(self.cleaned_data["cover"])

    def clean_clip(self):
        return film(self.cleaned_data["clip"])


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        widgets = {key: PortfolioWidget for key in ['logo', 'poster', 'reel']}
        fields = "__all__"

    def clean_poster(self):
        return photo(self.cleaned_data["poster"])

    def clean_logo(self):
        return photo(self.cleaned_data["logo"])

    def clean_reel(self):
        return film(self.cleaned_data["reel"])


@admin.register(Brand)
class Identity(admin.ModelAdmin):
    form = BrandForm

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not Brand.objects.exists()


@admin.register(Project)
class Projects(admin.ModelAdmin):
    form = ProjectForm
    list_display = ("title", "category", "position", "published")
    list_editable = ("position", "published")
    list_filter = ("category", "published")
    search_fields = ("title",)


@admin.register(Category)
class Categories(admin.ModelAdmin):
    list_display = ("name", "position", "visible")
    list_editable = ("position", "visible")
