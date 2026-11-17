from django.db import migrations


def cargar(apps, schema_editor):
    Especialidad = apps.get_model("directorio", "Especialidad")
    Especialidad.objects.get_or_create(slug="muestrista", defaults={"nombre": "Muestrista", "orden": 20, "sinonimos": "muestras,sastre"})


class Migration(migrations.Migration):
    dependencies = [("directorio", "0006_actividad_anuncios")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
