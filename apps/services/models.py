from django.db import models


class Service(models.Model):
    name = models.CharField("Nombre", max_length=90, unique=True)
    summary = models.TextField("Descripción")
    position = models.PositiveSmallIntegerField("Orden", default=0)
    visible = models.BooleanField("Publicado", default=True)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "servicio"

    def __str__(self):
        return self.name


class Package(models.Model):
    service = models.ForeignKey(Service, related_name="packages", on_delete=models.CASCADE)
    name = models.CharField("Nombre", max_length=90)
    details = models.TextField("Incluye")
    price = models.DecimalField("Precio USD", max_digits=10, decimal_places=2, null=True, blank=True)
    visible = models.BooleanField("Publicado", default=False)

    class Meta:
        verbose_name = "paquete"
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name="nonnegative_price")]

    def __str__(self):
        return self.name
