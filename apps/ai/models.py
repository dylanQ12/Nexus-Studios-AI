from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator


class Engine(models.Model):
    PROVIDERS = [("ollama","Ollama"),("studio","LM Studio"),("router","OpenRouter")]
    provider = models.CharField("Proveedor", max_length=10, choices=PROVIDERS)
    model = models.CharField("ID exacto del modelo", max_length=180)
    label = models.CharField("Nombre en el chat", max_length=64)
    enabled = models.BooleanField("Habilitado", default=False)
    customers = models.BooleanField("Disponible para clientes", default=False)
    premium = models.BooleanField("Calidad alta · solo superadministradores", default=False, editable=False)
    temperature = models.FloatField(default=0.65, validators=[MinValueValidator(0), MaxValueValidator(2)])
    top_p = models.FloatField(default=0.95, validators=[MinValueValidator(0.01), MaxValueValidator(1)])
    max_tokens = models.PositiveIntegerField(default=900, validators=[MinValueValidator(32),MaxValueValidator(4096)])
    input_rate = models.DecimalField("USD por millón de tokens de entrada",max_digits=14,decimal_places=6,
                                     blank=True,null=True,validators=[MinValueValidator(0)])
    output_rate = models.DecimalField("USD por millón de tokens de salida",max_digits=14,decimal_places=6,
                                      blank=True,null=True,validators=[MinValueValidator(0)])

    class Meta:
        verbose_name = "modelo de IA"
        verbose_name_plural = "modelos de IA"
        constraints = [models.UniqueConstraint(fields=["provider","model"],name="provider_model_unique")]

    def __str__(self):
        return self.label
