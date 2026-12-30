"""Consume el buzón configurado con acuses durables y reintentos idempotentes."""
import json
from django.core.management.base import BaseCommand, CommandError
from sitio.buzon_consumidor import configuracion, sincronizar, exportar_acuses


class Command(BaseCommand):
    help = "Importa el siguiente lote pendiente del consumidor configurado"

    def add_arguments(self, parser):
        parser.add_argument("--nicho")
        parser.add_argument("--limite", type=int)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **o):
        destino, ruta = configuracion()
        limite = o["limite"] if o["limite"] is not None else int(destino.get("max_por_lote", 50))
        if not 1 <= limite <= 1000:
            raise CommandError("El límite debe estar entre 1 y 1000")
        resultado = sincronizar(destino, ruta, limite=limite, nicho=o["nicho"], dry_run=o["dry_run"])
        if not o["dry_run"]:
            exportar_acuses(destino)
        self.stdout.write(json.dumps(resultado, ensure_ascii=False))
        if resultado["errores"]:
            raise CommandError("La importación tiene errores pendientes; se reintentará sin repetir confirmadas")
