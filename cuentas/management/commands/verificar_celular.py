import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from cuentas.models import normalizar_celular


class Command(BaseCommand):
    help = "Busca o marca un celular verificado para el bot de Telegram, sin abrir el Admin."

    def add_arguments(self, parser):
        parser.add_argument("accion", choices=["buscar", "marcar", "desmarcar"])
        parser.add_argument("celular", help="Celular de 9 dígitos (acepta +51)")
        parser.add_argument("--id", type=int, help="Id devuelto por la búsqueda")

    def handle(self, *args, **opciones):
        celular = normalizar_celular(opciones["celular"])
        if len(celular) != 9 or not celular.startswith("9"):
            raise CommandError("CELULAR_INVALIDO")
        usuarios = get_user_model().objects
        if opciones["accion"] == "buscar":
            filas = list(usuarios.filter(celular=celular).values(
                "pk", "nombre", "rol", "celular", "celular_verificado", "is_staff")[:2])
            dato = {"encontrado": bool(filas)}
            if filas:
                u = filas[0]
                dato.update({
                    "id": u["pk"],
                    "nombre": u["nombre"],
                    "rol": u["rol"],
                    "celular": "9···" + u["celular"][-3:],
                    "verificado": u["celular_verificado"],
                    "equipo": u["is_staff"],
                })
            self.stdout.write(json.dumps(dato, ensure_ascii=False, separators=(",", ":")))
            return
        if not opciones["id"]:
            raise CommandError("FALTA_ID")
        u = usuarios.filter(pk=opciones["id"], celular=celular).first()
        if u is None:
            raise CommandError("CUENTA_NO_ENCONTRADA")
        u.celular_verificado = opciones["accion"] == "marcar"
        u.save(update_fields=["celular_verificado"])
        self.stdout.write(json.dumps({
            "id": u.pk,
            "nombre": u.nombre,
            "celular": "9···" + u.celular[-3:],
            "verificado": u.celular_verificado,
        }, ensure_ascii=False, separators=(",", ":")))
