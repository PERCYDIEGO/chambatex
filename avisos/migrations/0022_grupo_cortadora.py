"""Percy 09-12-2026: grupos desplegables en Tipo de máquina («y los otros que están en el mismo grupo»). Cortadora vertical
y circular pasan a ser variantes de «Cortadora» (Recta y Remalladora ya lo eran)."""
from django.db import migrations


def adelante(apps, schema_editor):
    T = apps.get_model("directorio", "TipoMaquina")
    padre = T.objects.filter(slug="cortadora").first()
    if padre:
        T.objects.filter(pk=padre.pk).update(activo=True, orden=8, padre=None)
        T.objects.filter(slug__in=["cortadora-vertical", "cortadora-circular"]).update(padre=padre)


def atras(apps, schema_editor):
    apps.get_model("directorio", "TipoMaquina").objects.filter(slug__in=["cortadora-vertical", "cortadora-circular"]).update(padre=None)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0021_rectas_mecanica_o_automatica")]
    operations = [migrations.RunPython(adelante, atras)]
