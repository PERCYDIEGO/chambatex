from django.conf import settings

from .models import Configuracion
from .politica import POLITICA_VERSION

RUTA_QR_REPO = "qr/yape.jpg"


def _versiones():
    """?v= de los estáticos: cambia cuando cambia el archivo, así el celular los guarda 7 días sin quedar viejo."""
    import hashlib
    base = settings.BASE_DIR / "static"

    def h(*rutas):
        m = hashlib.md5()
        for r in rutas:
            try:
                m.update((base / r).read_bytes())
            except OSError:
                pass
        return m.hexdigest()[:8]
    return {"css": h("css/chambatex.css", "js/chambatex.js", "vendor/fuentes/fuentes.css", "vendor/phosphor/phosphor.css"),
            "fuente": h("vendor/fuentes/instrument.woff2"), "iconos": h("vendor/phosphor/Phosphor.woff2"),
            "qr": h(RUTA_QR_REPO)}


_VERSIONES = None


def _qr_repo():
    return (settings.BASE_DIR / "static" / RUTA_QR_REPO).is_file()


def sitio(request):
    global _VERSIONES
    if _VERSIONES is None or settings.DEBUG:
        _VERSIONES = _versiones()
    from django.utils.functional import SimpleLazyObject

    from chat.servicios import sin_leer_total
    from resenas.servicios import pendientes_de

    url_name = getattr(request.resolver_match, "url_name", "")
    pendientes = 0 if url_name in {"tratos", "escribir"} else pendientes_de(getattr(request, "user", None))
    u = getattr(request, "user", None)

    def _en_espera():  # Claude 27-11-2026: aviso guardado en el alta que espera la confirmación del celular
        if not (u and u.is_authenticated) or u.celular_verificado or u.is_staff or url_name == "verificar_celular":
            return 0
        from avisos.models import Aviso
        return Aviso.objects.filter(autor=u, estado=Aviso.Estado.ESPERA).count()
    return {"sitio": Configuracion.actual(), "modo_prueba": settings.MODO_PRUEBA,
            "chat_sin_leer": SimpleLazyObject(lambda: sin_leer_total(getattr(request, "user", None))),
            "resenas_pendientes": SimpleLazyObject(lambda: pendientes),
            "aviso_en_espera": SimpleLazyObject(_en_espera),
            "codigo_en_pantalla": settings.OTP_MOSTRAR_EN_PANTALLA,
            "politica_version": POLITICA_VERSION, "static_v": _VERSIONES,
            "qr_yape_repo": _qr_repo(), "turnstile_site_key": getattr(settings, "TURNSTILE_SITE_KEY", "")}

