"""Visitas a fichas: se suman en la caché (Redis en producción) y se pasan a la base
cada pocos minutos con `manage.py volcar_vistas`. Así una ficha popular o un robot que
recorre el sitemap no escribe en la base en cada visita."""
import re

from django.core.cache import cache
from django.db import transaction
from django.db.models import F

ROBOTS = re.compile(r"bot|crawl|spider|slurp|facebookexternalhit|preview|monitor|curl|wget|python", re.I)
LLAVE_LISTA = "vistas:pendientes"


def sumar_vista(request, perfil_id: int) -> None:
    if ROBOTS.search(request.META.get("HTTP_USER_AGENT", "")):
        return
    llave = f"vistas:{perfil_id}"
    if not cache.add(llave, 1, None):
        try:
            cache.incr(llave)
        except ValueError:
            cache.set(llave, 1, None)
    pendientes = cache.get(LLAVE_LISTA) or set()
    if perfil_id not in pendientes:
        pendientes.add(perfil_id)
        cache.set(LLAVE_LISTA, pendientes, None)


def volcar() -> int:
    from .models import Perfil
    pendientes = cache.get(LLAVE_LISTA) or set()
    cache.delete(LLAVE_LISTA)
    total = 0
    with transaction.atomic():
        for pk in pendientes:
            n = cache.get(f"vistas:{pk}") or 0
            if n:
                cache.decr(f"vistas:{pk}", n)
                Perfil.objects.filter(pk=pk).update(vistas=F("vistas") + n)
                total += n
    return total
