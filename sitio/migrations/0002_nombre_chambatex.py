from django.db import migrations, models


def renombrar(apps, schema_editor):
    """El nombre provisional 'Puntada' pasa a la marca definitiva 'ChambaTex' (11-11-2026).
    Solo cambia si nadie lo editó a mano desde el panel."""
    Configuracion = apps.get_model("sitio", "Configuracion")
    Configuracion.objects.filter(nombre_sitio="Puntada").update(nombre_sitio="ChambaTex")


def volver(apps, schema_editor):
    Configuracion = apps.get_model("sitio", "Configuracion")
    Configuracion.objects.filter(nombre_sitio="ChambaTex").update(nombre_sitio="Puntada")


class Migration(migrations.Migration):
    dependencies = [("sitio", "0001_initial")]
    operations = [
        migrations.AlterField("configuracion", "nombre_sitio", models.CharField(default="ChambaTex", max_length=60)),
        migrations.RunPython(renombrar, volver),
    ]
