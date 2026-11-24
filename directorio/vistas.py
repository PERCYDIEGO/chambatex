"""Visitas a fichas: se suman en la caché (Redis en producción) y se pasan a la base
cada pocos minutos con `manage.py volcar_vistas`. Así una ficha popular o un robot que
recorre el sitemap no escribe en la base en cada visita.
24-11-2026: en Vercel nadie corre ese comando (las visitas nunca llegaban a la base): ahora la propia visita
vuelca lo pendiente como mucho una vez cada VOLCAR_CADA segundos. También se guardan por día (VistaDia)."""
import re

from django.core.cache import cache
from django.db import transaction
from django.db.models import F

ROBOTS = re.compile(r"bot|crawl|spider|slurp|facebookexternalhit|preview|monitor|curl|wget|python", re.I)
LLAVE_LISTA = "vistas:pendientes"
VOLCAR_CADA = 300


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
    if cache.add("vistas:volcado", 1, VOLCAR_CADA):  # solo una visita cada 5 min hace el trabajo
        try:
            volcar()
        except Exception:  # una falla al volcar nunca debe tumbar la ficha
            pass


def volcar() -> int:
    from django.utils import timezone

    from .models import Perfil, VistaDia
    hoy = timezone.localdate()
    pendientes = cache.get(LLAVE_LISTA) or set()
    cache.delete(LLAVE_LISTA)
    total = 0
    with transaction.atomic():
        for pk in pendientes:
            n = cache.get(f"vistas:{pk}") or 0
            if n:
                cache.decr(f"vistas:{pk}", n)
                if not Perfil.objects.filter(pk=pk).update(vistas=F("vistas") + n):
                    continue  # la ficha ya no existe
                fila, creada = VistaDia.objects.get_or_create(perfil_id=pk, fecha=hoy, defaults={"n": n})
                if not creada:
                    VistaDia.objects.filter(pk=fila.pk).update(n=F("n") + n)
                total += n
    return total
