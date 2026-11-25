"""Límite de intentos por clave (IP, celular, usuario) usando la caché.

Con REDIS_URL el límite se comparte entre todos los procesos del servidor.
"""
import logging

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger("chambatex.limites")


def excede(clave: str, maximo: int, ventana_s: int) -> bool:
    """Suma un intento y dice si ya pasó el máximo dentro de la ventana."""
    llave = f"lim:{clave}"
    if cache.add(llave, 1, ventana_s):
        return False
    try:
        n = cache.incr(llave)
    except ValueError:
        cache.set(llave, 1, ventana_s)
        n = 1
    if n == maximo + 1:
        log.warning("Límite superado: %s (%s en %ss)", clave, maximo, ventana_s)
    return n > maximo


def sin_limite(usuario) -> bool:
    """Percy 25-11-2026: el superusuario no tiene límites (publicar, responder, reseñar, contactar…)."""
    return bool(getattr(usuario, "is_superuser", False))


def excede_usuario(usuario, clave: str, maximo: int, ventana_s: int) -> bool:
    """Freno por usuario (`clave` sin el id: «aviso», «wa»…). Al superusuario nunca lo frena."""
    return not sin_limite(usuario) and excede(f"{clave}:{usuario.id}", maximo, ventana_s)


def bloqueado(clave: str, maximo: int) -> bool:
    """¿Ya se pasó el máximo? Solo consulta, no suma (para contar solo los intentos fallidos)."""
    return (cache.get(f"lim:{clave}") or 0) >= maximo


def ip(request) -> str:
    """IP real del visitante. X-Forwarded-For lo puede escribir cualquiera: solo se usa
    detrás de nuestro propio proxy (PROXY_CONFIABLE=true) y se toma el ÚLTIMO valor,
    que es el que agregó ese proxy."""
    if settings.PROXY_CONFIABLE:
        reenviada = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if reenviada:
            return reenviada[-1]
    return request.META.get("REMOTE_ADDR", "")
