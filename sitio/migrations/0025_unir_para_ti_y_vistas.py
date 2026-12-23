"""Une las dos ramas de migraciones: «Para ti» + clases (0021-0023) y Novedad.vistas (0024, ya aplicada en producción)."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("sitio", "0023_clases_presenciales"), ("sitio", "0024_novedades_vistas")]
    operations = []
