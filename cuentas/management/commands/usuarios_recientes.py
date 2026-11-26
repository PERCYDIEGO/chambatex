import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Lista las cuentas más recientes para el bot, sin celulares completos."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=10)

    def handle(self, *args, **opciones):
        limite = max(1, min(opciones["limit"], 20))
        usuarios = get_user_model().objects.order_by("-pk")[:limite]
        filas = [{
            "id": usuario.pk,
            "nombre": usuario.nombre,
            "rol": usuario.get_rol_display(),
            "celular": "9···" + usuario.celular[-3:],
            "verificado": usuario.celular_verificado,
            "equipo": usuario.is_staff,
            "creado": timezone.localtime(usuario.creado).strftime("%d/%m %H:%M"),
        } for usuario in usuarios]
        self.stdout.write(json.dumps({
            "total": get_user_model().objects.count(),
            "usuarios": filas,
        }, ensure_ascii=False, separators=(",", ":")))
