from uuid import uuid4
from django.conf import settings
from django.db import models


class Factor(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    secret = models.BinaryField()
    version = models.UUIDField(default=uuid4)
    recovery = models.JSONField(default=list)
    last_step = models.BigIntegerField(default=-1)


class Device(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    label = models.CharField(max_length=80)
    seen = models.DateTimeField()
    expires = models.DateTimeField()
    revoked = models.BooleanField(default=False)


class Audit(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    event = models.CharField(max_length=100)
    created = models.DateTimeField(auto_now_add=True)
