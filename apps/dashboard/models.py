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


class Assignment(models.Model):
    class State(models.TextChoices):
        WAIT = "wait", "Pendiente"
        ACTIVE = "active", "En curso"
        DONE = "done", "Completada"

    project = models.ForeignKey("portal.Gallery", on_delete=models.CASCADE, related_name="assignments")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name="assignments", verbose_name="Responsable")
    title = models.CharField("Tarea", max_length=140)
    due = models.DateField("Fecha límite", db_index=True)
    state = models.CharField("Estado", max_length=8, choices=State, default=State.WAIT)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("due", "pk")
        indexes = [models.Index(fields=["owner","state","due"],name="desk_owner_state_due")]


class FollowUp(models.Model):
    inquiry = models.OneToOneField("public_site.Inquiry", on_delete=models.CASCADE)
    next_date = models.DateField("Próximo contacto", null=True, blank=True, db_index=True)
    note = models.CharField("Nota interna", max_length=450, blank=True)
