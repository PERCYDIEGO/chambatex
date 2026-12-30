"""Consume el buzón configurado con acuses durables y reintentos idempotentes."""
import json
from django.core.management.base import BaseCommand, CommandError
from sitio.buzon_consumidor import avisar_si_hay_perdida, completar_fotos, corregir_tipos, guardar_originales, configuracion, exportar_acuses, ocultar_pedidos_repetidos, reponer, sincronizar


class Command(BaseCommand):
    help = "Importa el siguiente lote pendiente del consumidor configurado"

    def add_arguments(self, parser):
        parser.add_argument("--nicho")
        parser.add_argument("--limite", type=int)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--reponer", action="store_true",
                            help="Cuenta los leads perdidos por las fallas del 19 al 22-12-2026; con --aplicar los reabre")
        parser.add_argument("--aplicar", action="store_true")

    def handle(self, *args, **o):
        destino, ruta = configuracion()
        if o["reponer"]:
            self.stdout.write(json.dumps(reponer(destino, ruta, aplicar=o["aplicar"]), ensure_ascii=False))
            return
        limite = o["limite"] if o["limite"] is not None else int(destino.get("max_por_lote", 50))
        if not 1 <= limite <= 1000:
            raise CommandError("El límite debe estar entre 1 y 1000")
        corregidos = {}
        if not o["dry_run"]:
            try:
                corregidos = {"corregidos": corregir_tipos(destino, ruta, aplicar=True)["leads"]}
            except Exception as exc:  # corregir tipos no debe frenar los leads nuevos: se reintenta en la próxima
                corregidos = {"corregidos_error": type(exc).__name__}
        resultado = sincronizar(destino, ruta, limite=limite, nicho=o["nicho"], dry_run=o["dry_run"])
        if not o["dry_run"]:
            exportar_acuses(destino)
            avisar_si_hay_perdida(destino, ruta)
            try:  # al final: el OCR tarda y los leads ya quedaron
                resultado["fotos"] = completar_fotos(destino, ruta)
            except Exception as exc:  # una foto que falla no tumba la carga: se reintenta en la próxima
                resultado["fotos_error"] = type(exc).__name__
            try:  # después de las fotos: la misma foto delata al mismo cliente en dos grupos
                resultado["repetidos"] = ocultar_pedidos_repetidos()
            except Exception as exc:
                resultado["repetidos_error"] = type(exc).__name__
            try:
                resultado["originales"] = guardar_originales(destino, ruta)
            except Exception as exc:
                resultado["originales_error"] = type(exc).__name__
            resultado.update(corregidos)
        self.stdout.write(json.dumps(resultado, ensure_ascii=False))
        if resultado["errores"]:
            raise CommandError("La importación tiene errores pendientes; se reintentará sin repetir confirmadas")
