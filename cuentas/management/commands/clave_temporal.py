"""Percy 02-12-2026: «debemos pasar una contraseña temporal que se autogenere y luego dentro le pida cambiarla».
Lo mismo que la acción del Admin «Dar contraseña temporal», pero para el bot de Telegram (/clave).
Uso: manage.py clave_temporal buscar 9XXXXXXXX  |  manage.py clave_temporal generar 9XXXXXXXX --id N
"""
import json
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from cuentas.models import normalizar_celular

ALFABETO = "abcdefghjkmnpqrstuvwxyz23456789"  # sin 0/o ni 1/l, para dictarla sin confusión (igual que el Admin)


class Command(BaseCommand):
    help = "Busca una cuenta o le genera una contraseña temporal (24 h, obliga a crear la suya al entrar)."

    def add_arguments(self, parser):
        parser.add_argument("accion", choices=["buscar", "generar"])
        parser.add_argument("celular")
        parser.add_argument("--id", type=int)

    def handle(self, *args, **o):
        celular = normalizar_celular(o["celular"])
        if len(celular) != 9 or not celular.startswith("9"):
            raise CommandError("CELULAR_INVALIDO")
        u = get_user_model().objects.filter(celular=celular, is_active=True).first()
        salida = lambda d: self.stdout.write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        if u is None:
            return salida({"encontrado": False})
        dato = {"encontrado": True, "id": u.pk, "nombre": u.nombre, "rol": u.rol, "celular": "9···" + u.celular[-3:],
                "equipo": u.is_staff or u.is_superuser,
                "ultimo_ingreso": timezone.localtime(u.last_login).strftime("%d/%m %H:%M") if u.last_login else ""}
        if o["accion"] == "buscar":
            return salida(dato)
        if o["id"] != u.pk:
            raise CommandError("CUENTA_NO_ENCONTRADA")
        if dato["equipo"]:
            raise CommandError("CUENTA_DEL_EQUIPO")  # el equipo cambia su contraseña desde su perfil
        temporal = "".join(secrets.choice(ALFABETO) for _ in range(8))
        u.set_password(temporal)
        u.debe_cambiar_clave = True
        u.clave_temporal_hasta = timezone.now() + timedelta(hours=24)
        u.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_hasta"])
        salida({**dato, "temporal": temporal, "vence": timezone.localtime(u.clave_temporal_hasta).strftime("%d/%m %H:%M")})
