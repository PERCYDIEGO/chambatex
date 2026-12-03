"""Borra los documentos de verificación revisados hace más de 30 días (Ley 29733). Corre a diario con limpiar_muestras."""
from django.core.management.base import BaseCommand

from directorio.verificacion import borrar_documentos_revisados


class Command(BaseCommand):
    help = "Borra documentos de verificación ya revisados (quedan solo las fotos de máquinas)."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=30)

    def handle(self, *args, **opciones):
        n = borrar_documentos_revisados(opciones["dias"])
        self.stdout.write(f"Documentos de verificación borrados: {n}")
