"""Borra los códigos de ingreso viejos (guardan el celular). En el servidor: una vez al día."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from cuentas.models import CodigoIngreso


class Command(BaseCommand):
    help = "Borra códigos de ingreso con más de 2 días"

    def handle(self, *args, **o):
        n, _ = CodigoIngreso.objects.filter(creado__lt=timezone.now() - timedelta(days=2)).delete()
        self.stdout.write(f"{n} códigos borrados")
