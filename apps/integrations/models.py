from django.conf import settings
from django.db import models


class Connection(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    secret = models.BinaryField(editable=False)
    calendar = models.CharField(max_length=512, blank=True)
    drive = models.BooleanField(default=False)
    agenda = models.BooleanField(default=False)
    linked = models.DateTimeField(auto_now_add=True)


class Link(models.Model):
    connection = models.ForeignKey(Connection, on_delete=models.CASCADE)
    project = models.ForeignKey("portal.Gallery", on_delete=models.CASCADE)
    folder = models.CharField(max_length=256, blank=True)
    ready = models.BooleanField(default=False)
    event = models.DateField(null=True)
    delivery = models.DateField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["connection","project"],name="google_project_once")]
