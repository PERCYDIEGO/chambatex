"""Pedidos de clientes (resumen anónimo) desde datos/pedidos_clientes.json, que arma scripts/exportar_hipertex.py.

Percy 25-11-2026: «serían todos los leads de clientes» (monetizar y generar necesidad). Council del mismo día:
solo prenda, cantidad, distrito y fecha. El archivo no trae texto, nombre, celular, foto ni enlace, y aquí se guarda
solo la huella HMAC de la clave. Lo de más de 7 días se BORRA (no se oculta): no hay por qué guardarlo.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from avisos.models import PedidoVisto
from directorio.management.commands.importar_hipertex import plano, ref_privada
from directorio.models import DIAS_RECIENTES, Zona


def momento(texto):
    """ISO con o sin zona («2026-11-25T09:29:42-05:00») → datetime con zona (Lima si no trae); None si no se entiende."""
    try:
        f = datetime.fromisoformat(str(texto))
    except ValueError:
        return None
    return f if timezone.is_aware(f) else timezone.make_aware(f)


class Command(BaseCommand):
    help = "Carga los pedidos de clientes (resumen anónimo) de los últimos días y borra los viejos"

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(Path(settings.BASE_DIR) / "datos" / "pedidos_clientes.json"))
        parser.add_argument("--dias", type=int, default=DIAS_RECIENTES)

    def handle(self, *args, **o):
        ruta = Path(o["archivo"])
        if not ruta.is_file():
            self.stdout.write(f"No hay {ruta.name}: nada que cargar")
            return
        filas = json.loads(ruta.read_text(encoding="utf-8"))
        ahora = timezone.now()
        desde = ahora - timedelta(days=o["dias"])
        zonas = {plano(z.nombre): z for z in Zona.objects.all()}
        nuevos = cambiados = 0
        with transaction.atomic():
            borrados, _ = PedidoVisto.objects.filter(publicado__lt=desde).delete()
            for f in filas:
                cuando = momento(f.get("fecha"))
                prendas = ", ".join(p for p in f.get("prendas") or [] if p)[:120]
                if not cuando or cuando < desde or cuando > ahora + timedelta(hours=1) or not prendas or not f.get("clave"):
                    continue
                datos = {"prendas": prendas, "cantidad": f.get("cantidad") or None,
                         "zona": zonas.get(plano(f.get("distrito"))), "publicado": cuando}
                obj, creado = PedidoVisto.objects.update_or_create(ref=ref_privada("pedido:" + f["clave"]), defaults=datos)
                nuevos += creado
                cambiados += not creado
        cache.delete("pedidos_vistos:resumen")
        self.stdout.write(f"Pedidos de clientes: {nuevos} nuevos, {cambiados} al día, {borrados} viejos borrados")
