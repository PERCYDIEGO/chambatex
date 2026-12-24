"""Pedidos de clientes (resumen anónimo) desde datos/pedidos_clientes.json, que arma scripts/exportar_hipertex.py.

Percy 25-11-2026: «serían todos los leads de clientes» (monetizar y generar necesidad). Council del mismo día:
prenda, cantidad, distrito y fecha; luego («los 3») también el enlace al post y el WhatsApp, que nunca va en el
HTML. Nunca el texto ni el nombre. Percy 06-12-2026 («coloca la foto del lead»): la foto de su post se publica
solo limpia (OCR + subir_foto: celulares tapados, sin autor); sin OCR no se sube. De la clave solo se guarda la huella HMAC. No se toca `oculto`
(lo que el cliente pidió quitar sigue quitado). Lo de más de 7 días se BORRA (no se oculta): no hay por qué guardarlo.
"""
Percy 21-12-2026: grupos de Facebook sospechosos o de otro país se bloquean automáticamente.
"""Conjunto de IDs de grupos de Facebook sospechosos o de otro país que no deben aparecer en ChambaTex."""
GRUPOS_FB_NEGROS = {
    "1040842253195369",  # grupo detectado en lead de otro país (21-12-2026)
}
import json
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from avisos.models import PedidoBloqueo, PedidoVisto
from directorio.management.commands import importar_hipertex
from directorio.management.commands.importar_hipertex import (ENLACE_OK, FOTO_OK, MINIATURAS, foto_cambio, foto_publicada,
                                                              plano, ref_privada, subir_foto)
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
        parser.add_argument("--miniaturas", default=str(MINIATURAS))
        parser.add_argument("--max-fotos", type=int, default=0, help="OCR de a lo más N fotos por corrida (0 = todas)")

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
        # fotos: OCR y subida al Storage ANTES de la transacción (como importar_avisos_personal)
        importar_hipertex._PUBLICADAS = None
        carpeta = Path(o["miniaturas"])
        recientes = [f for f in filas if (momento(f.get("fecha")) or desde) > desde]
        cajas = self._ocr(recientes, carpeta, o["max_fotos"])
        fotos = {}
        for f in recientes:
            nombre = str(f.get("imagen") or "")
            if nombre and nombre not in fotos:
                fotos[nombre] = subir_foto(nombre, carpeta, cajas.get(nombre))
        nuevos = cambiados = 0
        nuevos_telegram = []
        with transaction.atomic():
            # Claude 29-11-2026 (council negocio): borrar el pedido borraba en cascada su PedidoContacto y el taller
            # recuperaba su cupo semanal antes de tiempo. Si alguien lo contactó en los últimos 7 días, se queda sin
            # número ni enlace (Ley 29733) y oculto, solo para contar el cupo; se borra cuando ese contacto vence.
            viejos = PedidoVisto.objects.filter(publicado__lt=desde)
            cuentan = viejos.filter(contactos__creado__gte=ahora - timedelta(days=7)).distinct()
            cuentan.update(whatsapp="", enlace="", facebook="", foto="", oculto=True)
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
                         "facebook": f.get("facebook") if PERFIL_FB.match(f.get("facebook") or "") and not any(g in (f.get("facebook") or "") for g in GRUPOS_FB_NEGROS) else "",
                         "foto": fotos.get(str(f.get("imagen") or ""), "")}
                bloqueado = bool(datos["whatsapp"]) and PedidoBloqueo.huella_de(datos["whatsapp"]) in bloqueados
                if bloqueado:  # pidió no aparecer: ni su número ni su pedido, aunque vuelva a publicar
                    datos.update(whatsapp="", facebook="", foto="", oculto=True)
                obj, creado = PedidoVisto.objects.update_or_create(ref=ref_privada("pedido:" + f["clave"]), defaults=datos)
                nuevos += creado
                cambiados += not creado
                if creado and not bloqueado:
                    zona = datos["zona"].nombre if datos["zona"] else "zona sin decir"
                    nuevos_telegram.append((obj.pk, prendas, zona, cuando))
        repetidos = PedidoVisto.ocultar_repetidos()  # el mismo cliente en varios grupos: se muestra una vez
        # Percy 14-12-2026: ya no se avisa por Telegram cada lead de cliente nuevo (innecesario).
        cache.delete("pedidos_vistos:resumen")
        self.stdout.write(f"Pedidos de clientes: {nuevos} nuevos, {cambiados} al día, "
                          f"{borrados} viejos borrados")
        if repetidos:
            self.stdout.write(f"Repetidos ocultos: {repetidos}")

    def _ocr(self, filas, carpeta, maximo=0):
        """OCR de las fotos de pedidos sin publicar o que cambiaron en la PC (sin OCR no se publica)."""
        nombres = {str(f.get("imagen") or "") for f in filas}
        nombres = {n for n in nombres if FOTO_OK.match(n) and (carpeta / n).is_file()
                   and (foto_cambio(n, carpeta) or not foto_publicada(f"anuncios/{n.rsplit('.', 1)[0]}.webp"))}
        if not nombres:
            return {}
        from directorio.fotos_anuncio import ocr_cajas

        pendientes = sorted(nombres)[:maximo] if maximo else sorted(nombres)
        return {Path(r).name: c for r, c in ocr_cajas([str(carpeta / n) for n in pendientes]).items()}
