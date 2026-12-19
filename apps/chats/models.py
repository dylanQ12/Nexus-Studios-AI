import uuid
from django.db import models
from django.conf import settings


class Thread(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    tip = models.PositiveBigIntegerField(null=True, editable=False)
    scope = models.CharField(max_length=15)
    title = models.CharField(max_length=90)
    favorite = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-favorite","-updated")
        indexes = [models.Index(fields=["owner","scope","-updated"])]


class Turn(models.Model):
    thread = models.ForeignKey(Thread, related_name="turns",on_delete=models.CASCADE)
    previous = models.PositiveBigIntegerField(null=True, editable=False)
    question = models.TextField()
    profile = models.CharField(max_length=16, default="general")
    answer = models.TextField(blank=True)
    status = models.CharField(max_length=20,default="pending")
    engine = models.ForeignKey("ai.Engine",null=True,on_delete=models.SET_NULL)
    provider = models.CharField(max_length=30,default="catalog")
    model = models.CharField(max_length=180,default="Nexus")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]


class Usage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    provider = models.CharField(max_length=30)
    model = models.CharField(max_length=180)
    created = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20)
    latency_ms = models.PositiveIntegerField()
    input_tokens = models.PositiveIntegerField(null=True)
    output_tokens = models.PositiveIntegerField(null=True)
    estimated = models.BooleanField(default=False)
    cost = models.DecimalField(max_digits=18,decimal_places=9,null=True)
    cost_source = models.CharField(max_length=20,default="Sin dato")

    class Meta:
        indexes = [models.Index(fields=["created"],name="usage_created_idx")]
        verbose_name = "registro de consumo"
        verbose_name_plural = "consumo de IA"
