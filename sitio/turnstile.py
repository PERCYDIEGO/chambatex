import json
import logging
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings

log = logging.getLogger("chambatex.turnstile")
VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def activo(host: str = "") -> bool:
    if not (getattr(settings, "TURNSTILE_SITE_KEY", "") and getattr(settings, "TURNSTILE_SECRET_KEY", "")):
        return False
    hosts = getattr(settings, "TURNSTILE_HOSTS", [])
    return not (hosts and host and host.split(":")[0].lower() not in hosts)


def verificar(token: str, remoteip: str = "", host: str = "") -> bool:
    """Valida el token de Cloudflare Turnstile. Si no está configurado (o el dominio no está autorizado), no bloquea."""
    if not activo(host):
        return True
    token = (token or "").strip()
    if not token:
        return False
    datos = {"secret": settings.TURNSTILE_SECRET_KEY, "response": token}
    if remoteip:
        datos["remoteip"] = remoteip
    try:
        req = Request(VERIFY_URL, data=urlencode(datos).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urlopen(req, timeout=8) as resp:
            cuerpo = json.loads(resp.read().decode("utf-8", "ignore"))
        ok = bool(cuerpo.get("success"))
        if not ok:
            log.warning("Turnstile rechazado: %s", cuerpo.get("error-codes", []))
        return ok
    except Exception:
        log.exception("No se pudo verificar Turnstile")
        return False
