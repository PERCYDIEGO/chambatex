"""Percy 14-12-2026 («okey»): plan «Alerta al toque», S/ 5 al mes, solo maquinistas. avisos=0 a propósito: vacío querría
decir «sin límite» y contaría como el Ilimitado de S/ 30. Nace apagado: lo prende Configuración al cargar «WhatsApp de
las alertas» (si naciera prendido, la web anterior lo vendería a cualquiera mientras se publica la nueva)."""
from decimal import Decimal

from django.db import migrations

PLAN = dict(nombre="Alerta al toque", precio=Decimal("5"), avisos=0, dias=30, periodo="al mes", orden=3, activo=False,
            beneficios="1 resumen al día por WhatsApp con las chambas de tu oficio, los días que haya nuevas\n"
                       "Avisos en tu celular durante el día, si los activas en Para ti\n"
                       "Tienes que guardar nuestro número en tus contactos\n"
                       "Dura 30 días y no se renueva solo")


def cargar(apps, schema_editor):
    apps.get_model("avisos", "Plan").objects.get_or_create(codigo="alerta-al-toque", defaults=PLAN)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0024_maquinas_personal_30_dias")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
