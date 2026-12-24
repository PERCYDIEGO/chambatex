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
    return {"css": h("css/chambatex.css"), "denim": h("css/denim.css"),
            "js": h("js/chambatex.js"), "cuenta_css": h("css/cuenta_cta.css"),
            "fuentes_css": h("vendor/fuentes/fuentes.css"),
            "fuente": h("vendor/fuentes/instrument.woff2"), "iconos": h("vendor/phosphor/phosphor.css"),
            "font_iconos": h("vendor/phosphor/Phosphor.woff2"),
            "qr": h(RUTA_QR_REPO)}


def leads_actualizados():
    """Percy 28-11-2026: «que aparezca en la parte superior a la izquierda la fecha y hora de la última actualización
    de los leads». Es el fin de la última carga correcta desde la PC (automática o del botón del admin).
    Devuelve {"fin": datetime, "txt": "hoy a las 1:20 p. m.", "corto": "hoy 1:20 p. m."} o None."""
    from django.core.cache import cache
    from django.utils import timezone as tz

    from .models import Actualizacion

    def calcular():
        return (Actualizacion.objects.filter(estado=Actualizacion.Estado.OK, fin__isnull=False)
                .order_by("-fin").values_list("fin", flat=True).first()) or ""
    try:
        fin = cache.get_or_set("leads:actualizado:cabecera", calcular, 120)
    except Exception:  # noqa: BLE001 - sin base o sin caché la cabecera no debe romper la página
        return None
    if not fin:
        return None
    loc = tz.localtime(fin if tz.is_aware(fin) else tz.make_aware(fin))
    h = loc.hour % 12 or 12
    ampm = "a. m." if loc.hour < 12 else "p. m."
    dias = (tz.localdate() - loc.date()).days
    meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
    dia = "hoy" if dias == 0 else "ayer" if dias == 1 else f"el {loc.day} {meses[loc.month - 1]}"
    retrasados = (tz.localtime() - loc).total_seconds() >= 24 * 3600
    return {"fin": fin, "retrasados": retrasados, "txt": f"{dia} a {'la' if h == 1 else 'las'} {h}:{loc.minute:02d} {ampm}",
            "corto": f"{dia.removeprefix('el ')} {h}:{loc.minute:02d} {ampm}"}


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
    def _falta_ubicacion():  # Percy 14-12-2026: quien aún no dejó dirección exacta y GPS ve un aviso en todas las páginas
        if not (u and u.is_authenticated) or u.is_staff or url_name in {"mi_ficha", "salir"}:
            return None
        try:
            from .novedades import perfil_de
            p = perfil_de(u)
        except Exception:  # noqa: BLE001
            return None
        if p is None or not p.activo or p.tipo not in ("taller", "maquinista", "proveedor", "tienda"):
            return None
        if (p.direccion or "").strip() and p.tiene_gps:
            return None
        sin_dir = not (p.direccion or "").strip()
        sin_gps = not p.tiene_gps
        lugar = "tu vivienda" if p.tipo == "maquinista" else "tu local"
        # Con GPS guardado, «Para ti» prioriza la zona en los roles que ordenan por cercanía.
        if sin_dir and sin_gps:
            msg = "Completa la dirección de " + lugar + " y activa tu ubicación (opcional)"
            msg += "." if p.tipo == "tienda" else " para ver primero lo de tu zona."
        elif sin_dir:
            msg = "Falta la dirección de " + lugar + ". La usamos para verificar tu ficha."
        elif p.tipo == "tienda":
            msg = "Activa tu ubicación (opcional): es 1 toque y nos ayuda a ubicarte en tu zona."
        else:
            msg = "Activa tu ubicación (opcional): es 1 toque y en «Para ti» verás primero lo de tu zona."
        confianza = "Tu ubicación en el mapa nunca se muestra al público."
        return {"msg": msg, "sin_dir": sin_dir, "sin_gps": sin_gps, "confianza": confianza}
    return {"sitio": Configuracion.actual(),
            "indexable": es_indexable(request),
            "chat_sin_leer": SimpleLazyObject(lambda: sin_leer_total(getattr(request, "user", None))),
            "novedades_n": SimpleLazyObject(lambda: _novedades(u)),
            "resenas_pendientes": SimpleLazyObject(lambda: pendientes),
            "aviso_en_espera": SimpleLazyObject(_en_espera),
            "falta_ubicacion": SimpleLazyObject(_falta_ubicacion),
            "datos_actualizado": SimpleLazyObject(lambda: leads_actualizados() or {}),
            "codigo_en_pantalla": settings.OTP_MOSTRAR_EN_PANTALLA,
            "politica_version": POLITICA_VERSION, "static_v": _VERSIONES,
            "qr_yape_repo": _qr_repo(), "turnstile_site_key": _turnstile_key(request)}


def _novedades(u):
    """Campanita «Para ti» (Percy 03-12-2026): cuántas cosas nuevas hay para esta cuenta (caché de 5 min)."""
    from .novedades import contar_cache
    return contar_cache(u) if u is not None else 0


def _turnstile_key(request):
    from sitio.turnstile import activo
    try:
        host = request.get_host()
    except Exception:
        host = ""
    return getattr(settings, "TURNSTILE_SITE_KEY", "") if activo(host) else ""


def es_indexable(request):
    """Claude 01-12-2026: con DOMINIOS_INDEXABLES (Vercel) Google entra solo a esos dominios; sin la lista (PC, pruebas)
    manda MODO_PRUEBA como antes."""
    if settings.DOMINIOS_INDEXABLES:
        return request.get_host().split(":")[0].lower() in settings.DOMINIOS_INDEXABLES
    return not settings.MODO_PRUEBA
