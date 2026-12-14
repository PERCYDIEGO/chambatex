"""Percy 14-12-2026 («okey»): plan «Alerta al toque», S/ 5 al mes, solo maquinistas. avisos=0 a propósito: vacío querría
decir «sin límite» y contaría como el Ilimitado de S/ 30."""
from decimal import Decimal

from django.db import migrations

PLAN = dict(nombre="Alerta al toque", precio=Decimal("5"), avisos=0, dias=30, periodo="al mes", orden=3,
            beneficios="1 resumen al día por WhatsApp con las chambas de tu oficio\n"
                       "Avisos en tu celular durante el día, no solo uno por la tarde\n"
                       "Dura 30 días y no se renueva solo")


def cargar(apps, schema_editor):
    apps.get_model("avisos", "Plan").objects.get_or_create(codigo="alerta-al-toque", defaults=PLAN)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0024_maquinas_personal_30_dias")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
