"""Planes iniciales (decisión del 11-11-2026). Precios y beneficios se cambian en el panel."""
from decimal import Decimal

from django.db import migrations

PLANES = [
    dict(codigo="gratis", nombre="Gratis", precio=Decimal("0"), avisos=1, dias=None, dias_aviso=15, periodo="", orden=0,
         beneficios="1 aviso activo a la vez\nFicha con fotos en el directorio\nRecibir reseñas y responderlas"),
    dict(codigo="20-avisos", nombre="20 avisos", precio=Decimal("10"), avisos=20, dias=180, dias_aviso=15, dias_destacado=1,
         periodo="pago único", orden=1, recomendado=True,
         beneficios="20 avisos para buscar personal, trabajo o clientes\nCada aviso dura 15 días\nTu ficha sale destacada 1 día\nTienes 6 meses para usarlos"),
    dict(codigo="ilimitado", nombre="Ilimitado", precio=Decimal("30"), avisos=None, dias=30, dias_aviso=30, dias_destacado=30,
         periodo="al mes", orden=2,
         beneficios="Avisos sin límite por 30 días\nTu ficha sale destacada todo el mes\nCada aviso dura 30 días"),
]


def cargar(apps, schema_editor):
    Plan = apps.get_model("avisos", "Plan")
    for p in PLANES:
        Plan.objects.get_or_create(codigo=p["codigo"], defaults=p)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0002_initial")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
