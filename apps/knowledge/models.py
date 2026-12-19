from django.db import models


class Article(models.Model):
    title = models.CharField("Pregunta o título",max_length=140)
    keywords = models.CharField("Palabras clave",max_length=300,blank=True)
    body = models.TextField("Respuesta aprobada",max_length=3000)
    public = models.BooleanField("Visible para visitantes y clientes",default=False)
    active = models.BooleanField("Activo",default=False)

    class Meta:
        verbose_name = "respuesta del estudio"
        verbose_name_plural = "base de conocimiento"

    def __str__(self):
        return self.title
