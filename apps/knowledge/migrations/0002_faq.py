from django.db import migrations


def seed(apps, schema_editor):
    articles = apps.get_model("knowledge", "Article").objects.using(schema_editor.connection.alias)
    for title, keywords, body in [
        ("¿Dónde trabaja Nexus Studios?", "ubicación dirección trabajan ciudad zona cobertura",
         "Nuestra base está en Santa Rosa, El Oro, Ecuador. Indica el lugar del evento en Contacto para confirmar la cobertura."),
        ("¿Cómo recibo mis fotos?", "recibir descargas descargar",
         "Entra en Acceso clientes y abre tu proyecto. Cuando el estudio publique los archivos, podrás verlos y, si está habilitado, descargar el ZIP."),
        ("¿Cómo cotizo?", "cotizar cotización presupuesto contacto",
         "En Contacto, indica el servicio, la fecha, el lugar y qué quieres fotografiar o grabar. El equipo confirmará la disponibilidad y el precio.")
    ]:
        articles.get_or_create(title=title,defaults=dict(keywords=keywords,body=body,active=True,public=True))


class Migration(migrations.Migration):
    dependencies = [("knowledge","0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
