import json
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Value
from django.db.models.functions import Coalesce
from django.utils import timezone

WEB = "https://www.chambatex.pe/para-ti/"

MENSAJE = ("Hola {nombre}, soy ChambaTex. Quiero preguntarte una sola cosa: "
           "¿estás aprovechando al máximo la página? Si algo te falta, dime qué sería: "
           "tu respuesta me ayuda a mejorar. Vuelve cuando quieras: {web}")


def _hora(valor):
    if not valor:
        return "sin registro"
    return timezone.localtime(valor).strftime("%d/%m %H:%M")


def filas_activas(limite=10):
    usuarios = (get_user_model().objects.filter(is_active=True, is_staff=False)
                .annotate(veces=Coalesce("novedad__vistas", Value(0)))
                .order_by("-veces", "-novedad__vistas_en", "-last_login", "-pk")[:limite])
    filas = []
    for usuario in usuarios:
        novedad = getattr(usuario, "novedad", None)
        texto = MENSAJE.format(nombre=(usuario.nombre or "").split(" ")[0] or "", web=WEB)
        filas.append({
            "id": usuario.pk,
            "nombre": usuario.nombre,
            "rol": usuario.get_rol_display(),
            "celular": "9•••••" + usuario.celular[-3:],
            "vistas": usuario.veces,
            "para_ti": _hora(getattr(novedad, "vistas_en", None)),
            "entrada": _hora(usuario.last_login),
            "wa": f"https://wa.me/51{usuario.celular}?text={quote(texto)}",
        })
    return filas


class Command(BaseCommand):
    help = "Usuarios más activos de ChambaTex (veces que abrieron Para ti) en JSON para Telegram."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=10)

    def handle(self, *args, **opciones):
        limite = max(1, min(opciones["limit"], 20))
        self.stdout.write(json.dumps({"usuarios": filas_activas(limite)}, ensure_ascii=False,
                                     separators=(",", ":")))
