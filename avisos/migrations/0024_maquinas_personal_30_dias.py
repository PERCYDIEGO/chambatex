"""Percy 09-12-2026: «máquinas y personal, últimos 30 días los avisos». Los importados que ya estaban vencían a los
14 días de publicados: se alargan a 30 (los demás tipos no cambian)."""
from datetime import timedelta

from django.db import migrations
from django.db.models import Q


def adelante(apps, schema_editor):
    Aviso = apps.get_model("avisos", "Aviso")
    qs = Aviso.objects.filter(origen="importado").filter(Q(tipo="personal") | Q(categoria="maquina"))
    for a in qs.only("pk", "creado", "vence"):
        nuevo = a.creado + timedelta(days=30)
        if a.vence < nuevo:
            Aviso.objects.filter(pk=a.pk).update(vence=nuevo)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0023_rectas_regla_hipertex")]
    operations = [migrations.RunPython(adelante, migrations.RunPython.noop)]
