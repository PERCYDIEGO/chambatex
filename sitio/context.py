from django.conf import settings

from .models import Configuracion
from .politica import POLITICA_VERSION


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
            "fuente": h("vendor/fuentes/instrument.woff2"), "iconos": h("vendor/phosphor/Phosphor.woff2")}


_VERSIONES = None


def sitio(request):
    global _VERSIONES
    if _VERSIONES is None or settings.DEBUG:
        _VERSIONES = _versiones()
    return {"sitio": Configuracion.actual(), "modo_prueba": settings.MODO_PRUEBA,
            "codigo_en_pantalla": settings.OTP_MOSTRAR_EN_PANTALLA,
            "politica_version": POLITICA_VERSION, "static_v": _VERSIONES}

