from django.db import models


class Inquiry(models.Model):
    name = models.CharField("Nombre", max_length=100)
    email = models.EmailField("Correo")
    service = models.ForeignKey("services.Service", on_delete=models.PROTECT)
    message = models.TextField("Proyecto", max_length=1400)
    created = models.DateTimeField("Recibida", auto_now_add=True)
    handled = models.BooleanField("Atendida", default=False)

    class Meta:
        ordering = ["-created"]
        verbose_name = "solicitud"
        verbose_name_plural = "solicitudes"

    def __str__(self):
        return f"{self.name} · {self.service}"
