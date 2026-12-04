import json
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from sitio.visitas import resumen_del_dia


class Command(BaseCommand):
    help = "Visitantes distintos de hoy (y de ayer para comparar) en JSON, para el bot de Telegram."

    def add_arguments(self, parser):
        parser.add_argument("--fecha", default="", help="AAAA-MM-DD (por defecto hoy, hora de Lima)")

    def handle(self, *args, **opciones):
        fecha = date.fromisoformat(opciones["fecha"]) if opciones["fecha"] else timezone.localdate()
        hoy = resumen_del_dia(fecha)
        ayer = resumen_del_dia(fecha - timedelta(days=1))
        hoy["ayer"] = ayer["visitantes"]
        hoy["hora"] = timezone.localtime().strftime("%H:%M")
        self.stdout.write(json.dumps(hoy, ensure_ascii=False, separators=(",", ":")))
