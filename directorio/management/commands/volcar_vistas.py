"""Pasa a la base las visitas acumuladas en la caché. En el servidor: cada 10 minutos (cron)."""
from django.core.management.base import BaseCommand

from directorio.vistas import volcar


class Command(BaseCommand):
    help = "Guarda en la base las visitas a fichas acumuladas en la caché"

    def handle(self, *args, **o):
        self.stdout.write(f"{volcar()} visitas guardadas")
