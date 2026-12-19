from django.db import models
from django.conf import settings


class Contact(models.Model):
    client = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField("Teléfono", max_length=28, blank=True)
    city = models.CharField("Ciudad", max_length=90, blank=True)
    notes = models.TextField("Notas internas", max_length=1500, blank=True)


class Production(models.Model):
    project = models.OneToOneField("portal.Gallery", on_delete=models.CASCADE)
    photos = models.PositiveIntegerField("Fotos previstas", default=0)
    photos_done = models.PositiveIntegerField("Fotos completadas", default=0)
    videos = models.PositiveIntegerField("Videos previstos", default=0)
    videos_done = models.PositiveIntegerField("Videos completados", default=0)
    published = models.BooleanField("Mostrar cantidades al cliente", default=False)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(photos_done__lte=models.F("photos"),videos_done__lte=models.F("videos")),
            name="valid_production_progress")]
