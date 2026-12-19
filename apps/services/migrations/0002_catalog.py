from django.db import migrations


def seed(apps, schema_editor):
    model = apps.get_model("services", "Service")
    for i, (name, summary) in enumerate([
        ("Bodas", "Desde los preparativos hasta la pista de baile. Fotografía y video con el sonido de tus votos y las voces de tu familia."),
        ("Quinceañeras", "Sesión previa, retratos de familia y cobertura de la celebración. Podemos preparar un adelanto vertical para compartir."),
        ("Eventos", "Fotografía y video para cumpleaños, graduaciones, encuentros deportivos y eventos de empresa."),
        ("Sesiones fotográficas", "Retratos personales, maternidad y familia en estudio o en exteriores."),
        ("Producción audiovisual", "Documentales y contenido de marca. Trabajamos el guion, la dirección, el montaje, el color y el diseño sonoro."),
    ]):
        model.objects.get_or_create(name=name, defaults={"summary": summary, "position": i})


class Migration(migrations.Migration):
    dependencies = [("services", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
