from uuid import uuid4
from pathlib import Path
from django.db import models
from django.urls import reverse


def upload(instance, name):
    return f"portfolio/{uuid4().hex}{Path(name).suffix.lower()}"


class Category(models.Model):
    name = models.CharField("Nombre", max_length=45, unique=True)
    position = models.PositiveIntegerField("Orden", default=0)
    visible = models.BooleanField("Visible", default=True)

    class Meta:
        ordering = ("position", "pk")
        verbose_name = "categoría"

    def __str__(self):
        return self.name


class Project(models.Model):
    title = models.CharField("Título", max_length=75)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="Categoría")
    alt = models.CharField("Descripción de la foto", max_length=200)
    cover = models.FileField("Fotografía", upload_to=upload, help_text="JPG, PNG o WebP hasta 16 MB.")
    clip = models.FileField("Video", upload_to=upload, blank=True, help_text="MP4 H.264 hasta 100 MB. Usa un corte breve para la web.")
    position = models.PositiveIntegerField("Orden", default=0)
    published = models.BooleanField("Publicar en el sitio", default=False,
                                   help_text="Publica solo contenido autorizado para visitantes.")
    class Meta:
        ordering = ("position", "pk")
        verbose_name = "proyecto"

    def __str__(self):
        return self.title

    @property
    def photo(self):
        return asset(self.cover)

    @property
    def video(self):
        return asset(self.clip)


def asset(field):
    return reverse("public_asset", args=[Path(field.name).name]) if field else ""


class Brand(models.Model):
    page = models.JSONField(default=dict, editable=False)
    portrait = models.FileField("Fotografía del estudio", upload_to=upload, blank=True)
    social = models.FileField("Imagen para redes sociales", upload_to=upload, blank=True)
    logo = models.FileField("Logo claro o blanco", upload_to=upload, blank=True)
    poster = models.FileField("Imagen de portada", upload_to=upload, blank=True)
    reel = models.FileField("Reel principal MP4 H.264", upload_to=upload, blank=True)
    samples = models.BooleanField("Mostrar las muestras cuando no haya proyectos publicados", default=True)

    class Meta:
        verbose_name = "identidad visual"
        verbose_name_plural = "identidad visual"

    def __str__(self):
        return "Nexus Studios"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @property
    def mark(self):
        return asset(self.logo)

    @property
    def still(self):
        return asset(self.poster)

    @property
    def film(self):
        return asset(self.reel)

    @property
    def studio_image(self):
        return asset(self.portrait)

    @property
    def share_image(self):
        return asset(self.social)


class WebDraft(models.Model):
    data = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=0)
    updated = models.DateTimeField(auto_now=True)


class PageVersion(models.Model):
    data = models.JSONField()
    archived = models.DateTimeField(auto_now_add=True)
    archived_by = models.CharField(max_length=150)
