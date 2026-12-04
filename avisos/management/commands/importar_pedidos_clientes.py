"""Pedidos de clientes (resumen anónimo) desde datos/pedidos_clientes.json, que arma scripts/exportar_hipertex.py.

Percy 25-11-2026: «serían todos los leads de clientes» (monetizar y generar necesidad). Council del mismo día:
prenda, cantidad, distrito y fecha; luego («los 3») también el enlace al post y el WhatsApp, que nunca va en el
HTML. Nunca el texto, el nombre ni la foto; de la clave solo se guarda la huella HMAC. No se toca `oculto`
(lo que el cliente pidió quitar sigue quitado). Lo de más de 7 días se BORRA (no se oculta): no hay por qué guardarlo.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from avisos.models import PedidoBloqueo, PedidoVisto
from directorio.management.commands.importar_hipertex import ENLACE_OK, plano, ref_privada
from directorio.models import DIAS_RECIENTES, PERFIL_FB, Zona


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
        bloqueados = set(PedidoBloqueo.objects.values_list("huella", flat=True))
        nuevos = cambiados = 0
        with transaction.atomic():
            # Claude 29-11-2026 (council negocio): borrar el pedido borraba en cascada su PedidoContacto y el taller
            # recuperaba su cupo semanal antes de tiempo. Si alguien lo contactó en los últimos 7 días, se queda sin
            # número ni enlace (Ley 29733) y oculto, solo para contar el cupo; se borra cuando ese contacto vence.
            viejos = PedidoVisto.objects.filter(publicado__lt=desde)
            cuentan = viejos.filter(contactos__creado__gte=ahora - timedelta(days=7)).distinct()
            cuentan.update(whatsapp="", enlace="", facebook="", oculto=True)
            borrados, _ = viejos.exclude(pk__in=cuentan.values("pk")).delete()
            for f in filas:
                cuando = momento(f.get("fecha"))
                prendas = ", ".join(p for p in f.get("prendas") or [] if p)[:120]
                if not cuando or cuando < desde or cuando > ahora + timedelta(hours=1) or not prendas or not f.get("clave"):
                    continue
                enlace = f.get("enlace") or ""
                tel = str(f.get("tel") or "")
                datos = {"prendas": prendas, "cantidad": f.get("cantidad") or None,
                         "zona": zonas.get(plano(f.get("distrito"))), "publicado": cuando,
                         "enlace": enlace if ENLACE_OK.match(enlace) else "",
                         "whatsapp": tel if len(tel) == 9 and tel.isdigit() and tel.startswith("9") else "",
                         "facebook": f.get("facebook") if PERFIL_FB.match(f.get("facebook") or "") else ""}
                bloqueado = bool(datos["whatsapp"]) and PedidoBloqueo.huella_de(datos["whatsapp"]) in bloqueados
                if bloqueado:  # pidió no aparecer: ni su número ni su pedido, aunque vuelva a publicar
                    datos.update(whatsapp="", facebook="", oculto=True)
                obj, creado = PedidoVisto.objects.update_or_create(ref=ref_privada("pedido:" + f["clave"]), defaults=datos)
                nuevos += creado
                cambiados += not creado
        cache.delete("pedidos_vistos:resumen")
        self.stdout.write(f"Pedidos de clientes: {nuevos} nuevos, {cambiados} al día, {borrados} viejos borrados")
