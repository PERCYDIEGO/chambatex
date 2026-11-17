from django.db import migrations, models

VIEJO = "Talleres, maquinistas y proveedores textiles con reseñas reales"
NUEVO = "La chamba textil, al toque"


def cambiar(apps, schema_editor):
    """El eslogan de la marca ChambaTex reemplaza al lema provisional (solo si nadie lo editó)."""
    apps.get_model("sitio", "Configuracion").objects.filter(lema=VIEJO).update(lema=NUEVO)


def volver(apps, schema_editor):
    apps.get_model("sitio", "Configuracion").objects.filter(lema=NUEVO).update(lema=VIEJO)


class Migration(migrations.Migration):
    dependencies = [("sitio", "0002_nombre_chambatex")]
    operations = [
        migrations.AlterField("configuracion", "lema", models.CharField(default=NUEVO, max_length=140)),
        migrations.RunPython(cambiar, volver),
    ]
