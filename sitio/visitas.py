"""Cuenta visitantes distintos por día, aunque no tengan cuenta (Percy, 01-12-2026).

- Uno por persona y día: huella = sha256(SECRET_KEY|fecha|IP|navegador). La IP no se guarda.
- No cuentan: robots, prefetch, admin/estáticos/API, respuestas que no son una página.
- El equipo (Percy) no cuenta: usuario staff, o un navegador donde entró alguna vez con
  una cuenta staff (cookie `ct_equipo`), o cualquier visita desde la misma conexión que
  usó alguien del equipo ese día (se descuenta al armar el reporte, por `red`).
- Una sola escritura por visitante y día (la caché evita repetir la consulta).
"""
import hashlib
import re
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from directorio.vistas import ROBOTS

COOKIE_EQUIPO = "ct_equipo"
# Además de los robots: el chequeo del deploy (PowerShell), navegadores automáticos y monitores.
NO_PERSONAS = re.compile(r"powershell|headless|lighthouse|uptime|pingdom|vercel|playwright|node-fetch|axios|"
                         r"go-http|okhttp|java/|libwww|httpclient|scrapy", re.I)
SALTAR = ("/admin", "/static", "/media", "/salud", "/api", "/favicon", "/robots.txt", "/sitemap",
          "/manifest", "/sw.js", "/.well-known", "/__", "/cuenta/salir")
MOVIL = ("mobile", "android", "iphone", "ipad")
ORIGENES = [
    ("facebook", ("facebook.", "fb.", "fb.me", "messenger.")),
    ("whatsapp", ("whatsapp.", "wa.me", "l.wl.co")),
    ("tiktok", ("tiktok.",)),
    ("instagram", ("instagram.",)),
    ("google", ("google.",)),
]


def ip_real(request) -> str:
    """En Vercel, `x-real-ip` / `x-vercel-forwarded-for` los pone Vercel (no se pueden falsear);
    REMOTE_ADDR sería el mismo para todos. Fuera de Vercel, la regla de sitio.limites."""
    if getattr(settings, "EN_VERCEL", False):
        for cabecera in ("HTTP_X_REAL_IP", "HTTP_X_VERCEL_FORWARDED_FOR"):
            valor = request.META.get(cabecera, "").split(",")[0].strip()
            if valor:
                return valor
    from sitio.limites import ip

    return ip(request)


def _hash(*partes) -> str:
    return hashlib.sha256("|".join([settings.SECRET_KEY, *map(str, partes)]).encode()).hexdigest()[:24]


def origen_de(request) -> str:
    utm = (request.GET.get("utm_source") or "").lower()
    referente = (urlparse(request.META.get("HTTP_REFERER", "")).hostname or "").lower()
    if referente and referente == request.get_host().split(":")[0].lower():
        referente = ""  # navegación dentro del sitio
    texto = utm or referente
    if not texto:
        return "directo"
    for nombre, marcas in ORIGENES:
        if any(m in texto for m in marcas) or texto == nombre:
            return nombre
    return "otro"


def debe_contar(request, response) -> bool:
    if request.method != "GET" or response.status_code != 200:
        return False
    if not response.get("Content-Type", "").startswith("text/html"):
        return False
    if request.path.startswith(SALTAR):
        return False
    meta = request.META
    agente = meta.get("HTTP_USER_AGENT", "")
    if not agente or ROBOTS.search(agente) or NO_PERSONAS.search(agente):
        return False
    if "prefetch" in (meta.get("HTTP_PURPOSE", "") + meta.get("HTTP_SEC_PURPOSE", "")).lower():
        return False
    return True


class ContarVisitantes:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self.registrar(request, response)
        except Exception:  # contar visitas nunca debe tumbar una página
            pass
        return response

    def registrar(self, request, response):
        usuario = getattr(request, "user", None)
        es_staff = bool(usuario and usuario.is_authenticated and usuario.is_staff)
        if es_staff and not request.COOKIES.get(COOKIE_EQUIPO):
            response.set_cookie(COOKIE_EQUIPO, "1", max_age=400 * 24 * 3600, httponly=True,
                                samesite="Lax", secure=request.is_secure())
        try:
            self.anotar_paso(request, response, es_staff)
        except Exception:
            pass
        if not debe_contar(request, response):
            return
        hoy = timezone.localdate()
        ip = ip_real(request)
        agente = request.META.get("HTTP_USER_AGENT", "")
        huella = _hash(hoy, ip, agente)
        if not cache.add(f"vis:{hoy}:{huella}", 1, 26 * 3600):
            return  # ya contado hoy
        from sitio.models import VisitanteDia

        VisitanteDia.objects.get_or_create(fecha=hoy, huella=huella, defaults={
            "red": _hash(hoy, ip),
            "origen": origen_de(request),
            "movil": any(m in agente.lower() for m in MOVIL),
            "con_cuenta": bool(usuario and usuario.is_authenticated),
            "equipo": es_staff or bool(request.COOKIES.get(COOKIE_EQUIPO)),
            "pagina": request.path[:120],
            "campana": re.sub(r"[^a-z0-9_-]", "", (request.GET.get("utm_campaign") or "").lower())[:30],
        })


PASO_POR_RUTA = [  # GET de una página = llegó a ese paso
    (re.compile(r"^/cuenta/empecemos/"), "paso3"),
    (re.compile(r"^/cuenta/bienvenida/"), "paso2"),
    (re.compile(r"^/cuenta/crear-cuenta/"), "registro"),
    (re.compile(r"^/cuenta/entrar/"), "pidio_cuenta"),
    (re.compile(r"^/(avisos|talleres|maquinistas|proveedores|tiendas|maquinas|buscar)/"), "contenido"),
]


def paso_de(request, response) -> str:
    """Paso del embudo de registro que representa esta respuesta ('' si ninguno)."""
    ruta = request.path
    if request.method == "POST" and ruta.startswith("/cuenta/empecemos/") and response.status_code in (301, 302, 303):
        return "termino"
    if request.method != "GET" or response.status_code != 200:
        return ""
    if not response.get("Content-Type", "").startswith("text/html"):
        return ""
    for patron, paso in PASO_POR_RUTA:
        if patron.match(ruta):
            return paso
    return ""


def paso_producto(request, response):
    paso = getattr(request, "paso_producto", "")
    if paso == "busqueda_util" and debe_contar(request, response):
        return paso
    if paso == "pago_enviado" and request.method == "POST" and response.status_code == 302:
        return paso
    if request.path.startswith("/contactar/") and request.method == "POST" and response.status_code == 302:
        destino = urlparse(response.get("Location", ""))
        if destino.scheme == "https" and destino.hostname and destino.hostname != request.get_host().split(":")[0]:
            return "contacto"
    if debe_contar(request, response) and re.fullmatch(
        r"/(?:talleres|maquinistas|proveedores|tiendas|avisos|avisos/pedido|maquinas/ver)/[-\w]+/", request.path
    ) and not request.path.startswith(("/avisos/planes/", "/avisos/nuevo/")):
        return "detalle"
    return ""


def _anotar_paso(request, response, es_staff):
    pasos = {paso_de(request, response), paso_producto(request, response)} - {""}
    if not pasos:
        return
    agente = request.META.get("HTTP_USER_AGENT", "")
    if not agente or ROBOTS.search(agente) or NO_PERSONAS.search(agente):
        return
    hoy = timezone.localdate()
    ip = ip_real(request)
    huella = _hash(hoy, ip, agente)
    from sitio.models import PasoEmbudo

    for paso in pasos:
        if cache.add(f"emb:{hoy}:{huella}:{paso}", 1, 26 * 3600):
            PasoEmbudo.objects.get_or_create(fecha=hoy, huella=huella, paso=paso, defaults={
                "red": _hash(hoy, ip), "equipo": es_staff or bool(request.COOKIES.get(COOKIE_EQUIPO))})


ContarVisitantes.anotar_paso = staticmethod(_anotar_paso)


def embudo_del_dia(fecha=None, redes_equipo=None) -> list[tuple[str, str, int]]:
    from sitio.models import PasoEmbudo, VisitanteDia

    fecha = fecha or timezone.localdate()
    if redes_equipo is None:
        redes_equipo = set(VisitanteDia.objects.filter(fecha=fecha, equipo=True).values_list("red", flat=True))
        redes_equipo |= set(PasoEmbudo.objects.filter(fecha=fecha, equipo=True).values_list("red", flat=True))
    reales = PasoEmbudo.objects.filter(fecha=fecha, equipo=False).exclude(red__in=redes_equipo)
    por_paso = dict(reales.values_list("paso").annotate(total=Count("paso")))
    return [(clave, etiqueta, por_paso.get(clave, 0)) for clave, etiqueta in PasoEmbudo.PASOS]


def resumen_del_dia(fecha=None) -> dict:
    """Visitantes del día sin el equipo ni quien comparta su conexión ese día."""
    from django.contrib.auth import get_user_model
    from django.db.models import Count

    from sitio.models import VisitanteDia

    fecha = fecha or timezone.localdate()
    del_dia = VisitanteDia.objects.filter(fecha=fecha)
    redes_equipo = set(del_dia.filter(equipo=True).values_list("red", flat=True))
    reales = del_dia.filter(equipo=False).exclude(red__in=redes_equipo)
    total = reales.count()
    por_origen = dict(reales.values_list("origen").annotate(n=Count("pk")).values_list("origen", "n"))
    por_hora: dict[int, int] = {}
    for momento in reales.values_list("primera", flat=True):
        hora = timezone.localtime(momento).hour
        por_hora[hora] = por_hora.get(hora, 0) + 1
    paginas = list(reales.values("pagina").annotate(n=Count("pk")).order_by("-n")[:5])
    registrados = get_user_model().objects.filter(
        creado__date=fecha, is_staff=False).count()
    return {
        "fecha": fecha.isoformat(),
        "visitantes": total,
        "movil": reales.filter(movil=True).count(),
        "con_cuenta": reales.filter(con_cuenta=True).count(),
        "registrados": registrados,
        "por_origen": por_origen,
        "por_video": [[o, c, n] for o, c, n in reales.exclude(campana="").values_list("origen", "campana")
                      .annotate(n=Count("pk")).order_by("-n").values_list("origen", "campana", "n")],
        "por_hora": por_hora,
        "paginas": [(p["pagina"], p["n"]) for p in paginas],
        "excluidos_equipo": del_dia.count() - total,
        "embudo": [[c, e, n] for c, e, n in embudo_del_dia(fecha, redes_equipo)],
    }


# Percy 14-12-2026 («¿esos usuarios están usando la web en este momento?»): cuentas con actividad en los últimos 5 min.
EN_LINEA_MIN = 5


def _en_linea_dict():
    return cache.get("en_linea") or {}


def usuarios_en_linea():
    """Cantidad de cuentas (no staff) que abrieron una página en los últimos EN_LINEA_MIN minutos."""
    corte = timezone.now().timestamp() - EN_LINEA_MIN * 60
    return sum(1 for t in _en_linea_dict().values() if t >= corte)


class RegistrarEnLinea:
    """Anota la última actividad de cada cuenta (como mucho una vez por minuto). Sin IP, sin tabla nueva."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            u = getattr(request, "user", None)
            if (u and u.is_authenticated and not u.is_staff and request.method == "GET"
                    and not request.path.startswith(SALTAR) and response.status_code < 400):
                ahora = timezone.now().timestamp()
                datos = _en_linea_dict()
                if ahora - datos.get(u.pk, 0) >= 60:
                    datos = {k: t for k, t in datos.items() if t >= ahora - EN_LINEA_MIN * 60}
                    datos[u.pk] = ahora
                    cache.set("en_linea", datos, 3600)
        except Exception:  # nunca debe tumbar una página
            pass
        return response
