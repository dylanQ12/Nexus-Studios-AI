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

    @property
    def access_label(self):
        if not self.visible:
            return "Oculta"
        if self.expires and self.expires <= timezone.now():
            return "Vencida"
        return "Publicada"

    def get_absolute_url(self):
        return reverse("gallery", args=[self.pk])

    @classmethod
    def available(cls, user):
        return cls.objects.filter(client=user, visible=True).filter(
            models.Q(expires=None) | models.Q(expires__gt=timezone.now()))


class ActiveAssets(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(removed=False)


class Asset(models.Model):
    objects = ActiveAssets()
    all_files = models.Manager()
    removed = models.BooleanField(default=False, editable=False)
    position = models.PositiveIntegerField(default=2147483647, editable=False)
    gallery = models.ForeignKey(Gallery, on_delete=models.CASCADE, related_name="assets")
    original = models.FileField(upload_to=private_file)
    preview = models.FileField(upload_to=private_file)
    name = models.CharField("Archivo", max_length=240)
    video = models.BooleanField("Video", default=False)
    favorite = models.BooleanField("Favorito", default=False)
    album = models.CharField("Álbum", max_length=60, blank=True)
    cover = models.BooleanField(default=False, verbose_name="Portada")

    class Meta:
        ordering = ["position","pk"]
        verbose_name = "archivo"

    def __str__(self):
        return self.name


class Presentation(models.Model):
    gallery = models.OneToOneField(Gallery,on_delete=models.CASCADE,related_name="presentation")
    palette = models.CharField("Estilo",max_length=10,default="nexus",choices=[
        ("nexus","Nexus · azul"),("amber","Editorial · ámbar"),("pine","Bosque · verde"),("mono","Minimal · grafito")])
    watermark = models.CharField("Marca de agua en fotos",max_length=42,blank=True,
        help_text="Deja vacío para desactivar. Solo afecta a vistas previas y miniaturas.")
    token = models.UUIDField(unique=True,null=True,editable=False)
    password = models.CharField(max_length=200,blank=True,editable=False)
    views = models.PositiveBigIntegerField(default=0,editable=False)
    guests = models.PositiveBigIntegerField(default=0,editable=False)
    downloads = models.PositiveBigIntegerField(default=0,editable=False)


class ClientSpace(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    nickname = models.CharField("Nombre para el saludo",max_length=45,blank=True)
    photo = models.BinaryField(blank=True,default=bytes)
    has_photo = models.BooleanField(default=False)
    seen = models.JSONField(default=list)


class Selection(models.Model):
    gallery = models.OneToOneField(Gallery, on_delete=models.CASCADE, related_name="selection")
    limit = models.PositiveIntegerField()
    revision = models.PositiveIntegerField(default=1)
    picks = models.JSONField(default=list)
    submitted = models.DateTimeField(null=True)
    reviewed = models.BooleanField(default=False)


def cinema_file(instance, filename):
    return private_file(instance.asset, filename)


class Cut(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="cuts")
    number = models.PositiveIntegerField()
    source = models.FileField(upload_to=cinema_file)
    original = models.FileField(upload_to=cinema_file)
    name = models.CharField(max_length=240)
    poster = models.FileField(upload_to=cinema_file, blank=True)
    variants = models.JSONField(default=dict)
    duration = models.FloatField(default=0)
    quality = models.CharField(max_length=20, default="Principal")
    status = models.CharField(max_length=12,default="pending",choices=[
        ("pending","Por revisar"),("changes","Correcciones solicitadas"),("approved","Aprobado")])
    decided = models.DateTimeField(null=True)
    plays = models.PositiveBigIntegerField(default=0)
    downloads = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints=[models.UniqueConstraint(fields=["asset","number"],name="unique_video_cut")]


class Marker(models.Model):
    cut = models.ForeignKey(Cut,on_delete=models.CASCADE,related_name="markers")
    second = models.PositiveIntegerField()
    text = models.CharField(max_length=600)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering=["second","pk"]

    @property
    def clock(self):
        return f"{self.second//60:02d}:{self.second%60:02d}"


class Transfer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    gallery = models.ForeignKey(Gallery,on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    album = models.CharField(max_length=60,blank=True)
    size = models.BigIntegerField()
    received = models.BigIntegerField(default=0)
    fingerprint = models.CharField(max_length=64)
    state = models.CharField(max_length=12,default="upload",choices=[
        ("upload","En carga"),("queued","En cola"),("working","Procesando"),
        ("failed","Error de conversión"),("ready","Listo para publicar"),("published","Publicado")])
    asset = models.OneToOneField(Asset,on_delete=models.CASCADE,null=True)
    updated = models.DateTimeField(auto_now=True)

    @property
    def percent(self):
        return self.received*100//self.size

    @property
    def folder(self):
        return Path(settings.MEDIA_ROOT)/"private"/str(self.gallery_id)/"incoming"/self.pk.hex
