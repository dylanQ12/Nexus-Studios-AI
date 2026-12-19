import uuid
from pathlib import Path
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


def private_file(instance, filename):
    return f"private/{instance.gallery_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Gallery(models.Model):
    class Stage(models.TextChoices):
        BOOKED = "booked", "Reserva confirmada"
        SHOOT = "shoot", "Producción"
        EDIT = "edit", "Edición"
        REVIEW = "review", "Selección"
        DONE = "done", "Entrega final"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               limit_choices_to={"role":"client","is_superuser":False,"is_active":True},
                               verbose_name="Cliente")
    title = models.CharField("Proyecto", max_length=100)
    date = models.DateField("Fecha del evento", db_index=True, blank=True, null=True)
    due = models.DateField("Entrega prevista", db_index=True, blank=True, null=True)
    stage = models.CharField("Etapa", choices=Stage, max_length=12, default=Stage.BOOKED)
    note = models.TextField("Mensaje al cliente", blank=True, max_length=600)
    visible = models.BooleanField("Mostrar al cliente", default=False)
    download = models.BooleanField("Permitir descargas", default=False)
    expires = models.DateTimeField("Vencimiento de la galería", blank=True, null=True,
                                   help_text="En blanco mantiene el acceso hasta que la ocultes.")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "galería privada"
        verbose_name_plural = "galerías privadas"
        ordering = ["-created"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("gallery", args=[self.pk])

    @classmethod
    def available(cls, user):
        return cls.objects.filter(client=user, visible=True).filter(
            models.Q(expires=None) | models.Q(expires__gt=timezone.now()))


class Asset(models.Model):
    gallery = models.ForeignKey(Gallery, on_delete=models.CASCADE, related_name="assets")
    original = models.FileField(upload_to=private_file)
    preview = models.FileField(upload_to=private_file)
    name = models.CharField("Archivo", max_length=240)
    video = models.BooleanField("Video", default=False)
    favorite = models.BooleanField("Favorito", default=False)
    cover = models.BooleanField(default=False, verbose_name="Portada")

    class Meta:
        ordering = ["pk"]
        verbose_name = "archivo"

    def __str__(self):
        return self.name
