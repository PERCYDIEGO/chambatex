from django.core.management.base import BaseCommand

from resenas.servicios import enviar_recordatorios


class Command(BaseCommand):
    help = "Avisa en el chat a quien cerró un trato y todavía no reseñó (máx. 2 avisos)."

    def handle(self, *args, **opciones):
        n = enviar_recordatorios()
        self.stdout.write(f"Recordatorios de reseña enviados: {n}")
