from decimal import Decimal, InvalidOperation

from django import template
from django.utils.safestring import mark_safe

from sitio.avatar import FONDOS as _FONDOS, GORRA as _GORRA, PELO as _PELO, PIEL as _PIEL, ROPA as _ROPA

register = template.Library()


@register.filter
def soles(valor):
    """Monto como se escribe en Perú: S/ 1,500.00"""
    try:
        d = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        return valor
    return f"S/ {d:,.2f}"


@register.filter
def puntaje(valor):
    """Calificación con punto decimal: 4.6"""
    try:
        return f"{float(valor):.1f}"
    except (TypeError, ValueError):
        return ""


@register.filter
def celular(valor):
    d = "".join(c for c in str(valor or "") if c.isdigit())[-9:]
    return f"{d[:3]} {d[3:6]} {d[6:]}" if len(d) == 9 else valor


@register.filter
def porcentaje(valor, base=5):
    try:
        return f"{float(valor) / float(base) * 100:.0f}"
    except (TypeError, ValueError, ZeroDivisionError):
        return "0"


@register.simple_tag(takes_context=True)
def url_con(context, **cambios):
    """Misma URL de búsqueda cambiando o quitando parámetros (valor None = quitar)."""
    q = context["request"].GET.copy()
    for k, v in cambios.items():
        q.pop(k, None)
        if v not in (None, ""):
            q[k] = v
    q.pop("pagina", None)
    return "?" + q.urlencode() if q else "?"


@register.simple_tag(takes_context=True)
def url_con_par(context, clave, valor):
    """Como url_con, con el nombre del parámetro variable (filtros de Avisos, 07-12-2026)."""
    return url_con(context, **{clave: valor})


@register.simple_tag(takes_context=True)
def url_con_nada(context, clave):
    """Quita un parámetro de nombre variable (quitar un filtro de Avisos)."""
    return url_con(context, **{clave: None})


@register.simple_tag(takes_context=True)
def url_sin_valor(context, clave, valor):
    """Quita un valor de un filtro de varios valores (?zona=a&zona=b)."""
    q = context["request"].GET.copy()
    valores = [v for v in q.getlist(clave) if v != str(valor)]
    q.setlist(clave, valores)
    q.pop("pagina", None)
    return "?" + q.urlencode() if q else "?"


@register.simple_tag(takes_context=True)
def url_con_valor(context, clave, valor):
    """Agrega un valor a un filtro de varios valores sin quitar los otros (pastillas de /maquinas/, 27-11-2026)."""
    q = context["request"].GET.copy()
    valores = [v for v in q.getlist(clave) if v != str(valor)] + [str(valor)]
    q.setlist(clave, valores)
    q.pop("pagina", None)
    return "?" + q.urlencode()


WHATSAPP = open(__file__.rsplit("sitio", 1)[0] + "static/icons/whatsapp.svg", encoding="utf-8").read()
WHATSAPP = WHATSAPP.replace('<svg role="img"', '<svg class="ico-wa" aria-hidden="true" focusable="false"').replace("<title>WhatsApp</title>", "")


@register.simple_tag
def icono_whatsapp():
    return mark_safe(WHATSAPP)


@register.filter
def widget(campo):
    """Dibuja el campo con aria-invalid y aria-describedby cuando tiene error o ayuda."""
    attrs = {}
    ids = []
    if campo.help_text:
        ids.append(f"{campo.auto_id}-ayuda")
    if campo.errors:
        attrs["aria-invalid"] = "true"
        ids.append(f"{campo.auto_id}-error")
    if ids:
        attrs["aria-describedby"] = " ".join(ids)
    return campo.as_widget(attrs=attrs)


@register.filter
def iniciales(nombre):
    partes = [p for p in "".join(c if c.isalpha() or c == " " else " " for c in str(nombre or "")).split() if p]
    return "".join(p[0] for p in partes[:2]).upper() or "?"


@register.filter
def tono(texto):
    """Tono estable a partir del texto, para avatares y fichas sin foto."""
    # solo azules e índigos (205–250), para que el listado no se llene de verdes y marrones ajenos a la marca
    return 205 + sum(ord(c) * (i + 7) for i, c in enumerate(str(texto or ""))) % 46


@register.filter
def estrellas(valor):
    try:
        n = round(float(valor))
    except (TypeError, ValueError):
        n = 0
    return "★" * n + "☆" * (5 - n)


@register.filter
def get_item(diccionario, clave):
    return (diccionario or {}).get(clave)


@register.filter
def grupo_icono(nombre_grupo):
    """Ícono Phosphor para cada grupo de operaciones de armado."""
    iconos = {
        'corte': 'ph-scissors',
        'preparación': 'ph-gear-six',
        'preparacion': 'ph-gear-six',
        'costura': 'ph-needle',
        'acabados': 'ph-sparkle',
        'terminados': 'ph-check-circle',
        'control': 'ph-clipboard-text',
        'embalaje': 'ph-box',
        'empaque': 'ph-box',
        'planchado': 'ph-iron',
        'lavado': 'ph-droplet',
        'bordado': 'ph-star-four',
        'estampado': 'ph-paint-brush',
        'corte y marcado': 'ph-scissors',
        'preparación y marcado': 'ph-gear-six',
        'preparacion y marcado': 'ph-gear-six',
        'costura principal': 'ph-needle',
        'acabados finales': 'ph-sparkle',
    }
    clave = str(nombre_grupo or '').lower().strip()
    return iconos.get(clave, 'ph-list-numbers')


@register.filter
def estrellas_html(valor):
    """Estrellas con el mismo ícono del resto de la web (llenas y vacías)."""
    try:
        n = round(float(valor))
    except (TypeError, ValueError):
        n = 0
    llena = '<i class="ph-fill ph-star" aria-hidden="true"></i>'
    vacia = '<i class="ph ph-star" aria-hidden="true"></i>'
    return mark_safe(llena * n + vacia * (5 - n))


@register.filter
def cuerpo_html(texto):
    """Texto de un artículo a HTML seguro: párrafos, «## » subtítulos y «- » listas. Todo se escapa."""
    from django.utils.html import escape
    bloques = []
    for bloque in str(texto or "").replace("\r\n", "\n").split("\n\n"):
        lineas = [l.strip() for l in bloque.strip().split("\n") if l.strip()]
        if not lineas:
            continue
        if lineas[0].startswith("## "):
            bloques.append(f"<h2>{escape(lineas[0][3:])}</h2>")
            lineas = lineas[1:]
            if not lineas:
                continue
        if all(l.startswith("- ") for l in lineas):
            bloques.append("<ul>" + "".join(f"<li>{escape(l[2:])}</li>" for l in lineas) + "</ul>")
        else:
            bloques.append("<p>" + "<br>".join(escape(l) for l in lineas) + "</p>")
    return mark_safe("".join(bloques))


# Ícono de cada prenda (Phosphor). Servicios y rubros ya traen su ícono en el catálogo (campo «icono»).
ICONO_PRENDA = {
    "polos": "ph-t-shirt", "jeans": "ph-pants", "pantalones": "ph-pants", "shorts": "ph-pants",
    "bebe-y-ninos": "ph-baby", "casacas": "ph-hoodie", "poleras-y-hoodies": "ph-hoodie", "vestidos": "ph-dress",
    "ropa-deportiva": "ph-person-simple-run", "buzos": "ph-person-simple-run", "blusas": "ph-shirt-folded",
    "camisas": "ph-shirt-folded", "lenceria": "ph-heart", "uniformes": "ph-briefcase",
    "chompas-y-tejido": "ph-spiral", "gorras-y-accesorios": "ph-baseball-cap",
}
# Color por familia (matiz HSL): así se distingue de un vistazo qué es cada tarjeta, sin fotos inventadas
MATIZ_TIPO = {"taller": 230, "proveedor": 178, "maquinista": 30, "tienda": 330}  # = --tipo-h del CSS (25-11-2026)


# Percy 25-11-2026: un ícono y un color por TIPO (taller, maquinista, servicio, tienda), el mismo en pestañas,
# tarjetas y ficha, para distinguirlos de un vistazo. icono_ficha (abajo) sigue diciendo QUÉ hace (su prenda...).
INSIGNIA_TIPO = {
    "taller": ("ph-factory", "Taller"),
    "maquinista": ("ph-needle", "Personal"),
    "proveedor": ("ph-scissors", "Servicio"),
    "tienda": ("ph-storefront", "Tienda"),
}
ICONO_TIPO = {t: v[0] for t, v in INSIGNIA_TIPO.items()}  # respaldo de icono_ficha: el mismo ícono del tipo
RUTA_A_TIPO = {"talleres": "taller", "maquinistas": "maquinista", "proveedores": "proveedor", "tiendas": "tienda"}


def _tipo(valor):
    tipo = getattr(valor, "tipo", valor)
    return RUTA_A_TIPO.get(tipo, tipo) if isinstance(tipo, str) else ""


@register.filter
def icono_tipo(valor):
    """Ícono del tipo de ficha. Acepta una ficha, un tipo («taller») o una ruta («talleres»)."""
    return INSIGNIA_TIPO.get(_tipo(valor), INSIGNIA_TIPO["taller"])[0]


@register.filter
def nombre_tipo(valor):
    """Nombre corto del tipo para la insignia: Taller, Personal, Servicio, Tienda. El personal muestra su oficio
    («Muestrista», «Rectista») si lo eligió (Percy 25-11-2026)."""
    if getattr(valor, "tipo", "") == "maquinista" and getattr(valor, "especialidad_id", None):
        return valor.especialidad.nombre
    return INSIGNIA_TIPO.get(_tipo(valor), ("", "Ficha"))[1]


@register.filter
def clase_tipo(valor):
    """Clase CSS con el color del tipo (tipo-taller, tipo-maquinista…)."""
    return f"tipo-{_tipo(valor) or 'taller'}"


@register.filter
def icono_ficha(perfil):
    """Ícono que mejor dice qué hace la ficha: su prenda, su servicio o lo que vende."""
    try:
        if perfil.tipo == "tienda":
            r = next(iter(perfil.rubros.all()), None)
            return r.icono if r and r.icono else ICONO_TIPO["tienda"]
        if perfil.tipo == "proveedor":
            s = next(iter(perfil.servicios.all()), None)
            return s.icono if s and s.icono else ICONO_TIPO["proveedor"]
        if perfil.tipo == "taller":
            p = next(iter(perfil.prendas.all()), None)
            return ICONO_PRENDA.get(p.slug, "ph-t-shirt") if p else ICONO_TIPO["taller"]
    except AttributeError:
        pass
    return ICONO_TIPO.get(getattr(perfil, "tipo", ""), "ph-t-shirt")


@register.filter
def tono_ficha(perfil):
    """Matiz de la familia ± 6°, estable por ficha (que no se vean todas idénticas)."""
    base = MATIZ_TIPO.get(getattr(perfil, "tipo", ""), 230)
    return base + (tono(getattr(perfil, "slug", "")) % 13) - 6


@register.filter
def icono_prenda(prenda):
    """Ícono Phosphor de una prenda del catálogo (por su slug)."""
    return ICONO_PRENDA.get(getattr(prenda, "slug", ""), "ph-t-shirt")


# Ícono de cada punto que se califica en las reseñas (como las categorías de Airbnb)
ICONO_DIM = {
    "Calidad": "ph-medal", "Cumple plazos": "ph-calendar-check", "Paga puntual": "ph-money", "Trato": "ph-handshake",
    "Rapidez": "ph-lightning", "Puntualidad": "ph-clock", "Responsable": "ph-shield-check", "Precio justo": "ph-tag",
    "Atención": "ph-chats-circle", "Cumple lo ofrecido": "ph-check-circle",
}


@register.filter
def icono_dim(nombre):
    return ICONO_DIM.get(str(nombre), "ph-star")


# ------------------------------------------------------------------ avatar ilustrado (18-11-2026)
# Percy: «cada perfil debería tener como un avatar para que sea más amigable». Sin foto, cada ficha tiene un
# personaje propio (piel, peinado, ropa y fondo salen de su slug, siempre el mismo) con la cinta métrica del rubro.
# SVG en línea: no pide nada a internet y pesa ~1 KB.
from functools import lru_cache  # noqa: E402
import hashlib as _hashlib  # noqa: E402

def _pelo(estilo, color, extra):
    """(detrás de la cabeza, encima de la cabeza)."""
    if estilo == 0:  # corto
        return "", f'<path d="M19 28c-1-11 6-17 13-17s14 6 13 17c-2-6-6-9-13-9s-11 3-13 9z" fill="{color}"/>'
    if estilo == 1:  # largo
        return (f'<path d="M17 30c-1-13 6-19 15-19s16 6 15 19l1 15-8-4H24l-8 4z" fill="{color}"/>',
                f'<path d="M19 27c0-9 6-14 13-14s13 5 13 14c-4-5-8-7-13-7s-9 2-13 7z" fill="{color}"/>')
    if estilo == 2:  # moño
        return "", (f'<circle cx="32" cy="11" r="5" fill="{color}"/>'
                    f'<path d="M19 28c-1-10 6-15 13-15s14 5 13 15c-3-6-7-8-13-8s-10 2-13 8z" fill="{color}"/>')
    if estilo == 3:  # gorra
        return "", (f'<path d="M18 26c0-9 6-14 14-14s14 5 14 14z" fill="{extra}"/>'
                    f'<path d="M32 24h17a2 2 0 0 1 0 4H32z" fill="{extra}"/><path d="M18 26h28" stroke="rgb(0 0 0/.18)" stroke-width="1.5"/>')
    if estilo == 4:  # crespo
        bolas = "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"/>'
                        for x, y in ((21, 22), (26, 16), (32, 14), (38, 16), (43, 22), (19, 28), (45, 28)))
        return "", bolas
    # pañuelo (muy común en el taller)
    return "", (f'<path d="M18 28c-1-10 6-16 14-16s15 6 14 16c-4-5-8-7-14-7s-10 2-14 7z" fill="{extra}"/>'
                f'<circle cx="46" cy="25" r="3" fill="{extra}"/><path d="M47 26l4 5-5-1z" fill="{extra}"/>'
                f'<path d="M22 20q10-5 20 0" stroke="#fff" stroke-opacity=".5" stroke-width="1.2" fill="none" stroke-dasharray="2 2"/>')


@lru_cache(maxsize=4096)
def _svg_personaje(semilla, piel="", pelo="", peinado="", ropa="", fondo="", lentes="", genero="", sonrisa="", accesorio=""):
    h = _hashlib.sha1((semilla or "perfil").encode()).digest()

    def _elegir(valor, por_defecto, total):
        try:
            indice = int(valor)
        except (TypeError, ValueError):
            return por_defecto
        return indice if 0 <= indice < total else por_defecto

    fondo_c = _FONDOS[_elegir(fondo, h[0] % len(_FONDOS), len(_FONDOS))]
    piel_c = _PIEL[_elegir(piel, h[1] % len(_PIEL), len(_PIEL))]
    pelo_c = _PELO[_elegir(pelo, h[2] % len(_PELO), len(_PELO))]
    ropa_c = _ROPA[_elegir(ropa, h[3] % len(_ROPA), len(_ROPA))]
    extra_c = _GORRA[_elegir(accesorio, h[4] % len(_GORRA), len(_GORRA))]
    estilo = _elegir(peinado, h[5] % 6, 6)
    tipo_lentes = lentes or ("redondos" if h[6] % 5 == 0 else "no")
    if tipo_lentes not in ("no", "redondos", "cuadrados"):
        tipo_lentes = "no"
    if genero not in ("mujer", "hombre"):
        genero = ""
    indice_sonrisa = _elegir(sonrisa, h[7] % 3, 3)
    sonrisa_d = ("M28 35q4 4 8 0", "M28.5 35q3.5 2.5 7 0", "M29 34.5q3 3.5 6 0")[indice_sonrisa]
    atras, encima = _pelo(estilo, pelo_c, extra_c)
    if tipo_lentes == "cuadrados":
        ojos = ('<g fill="none" stroke="#1B1E29" stroke-width="1.4">'
                '<rect x="23.5" y="26.5" width="7" height="6.5" rx="1.6"/>'
                '<rect x="33.5" y="26.5" width="7" height="6.5" rx="1.6"/>'
                '<path d="M30.5 29.5h3"/></g>')
    elif tipo_lentes == "redondos":
        ojos = ('<g fill="none" stroke="#1B1E29" stroke-width="1.4"><circle cx="27" cy="29.5" r="3.3"/><circle cx="37" cy="29.5" r="3.3"/>'
                '<path d="M30.3 29.5h3.4"/></g>')
    else:
        ojos = ""
    detalle = ""
    if genero == "mujer":
        detalle = ('<circle cx="19" cy="32" r="1.8" fill="#F0B34A"/><circle cx="45" cy="32" r="1.8" fill="#F0B34A"/>')
    elif genero == "hombre":
        detalle = (f'<path d="M24 37.5q8 6 16 0" stroke="{pelo_c}" stroke-opacity=".3" '
                   'stroke-width="2.6" fill="none" stroke-linecap="round"/>')
    return mark_safe(
        '<svg class="av-svg" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">'
        f'<circle cx="32" cy="32" r="32" fill="{fondo_c}"/>'
        '<g>'
        f'{atras}'
        f'<path d="M8 66c0-14 11-21 24-21s24 7 24 21z" fill="{ropa_c}"/>'
        f'<rect x="28" y="38" width="8" height="9" rx="3" fill="{piel_c}"/>'
        '<path d="M22 47c3 7 7 12 7 19M42 47c-3 7-7 12-7 19" stroke="#F0B34A" stroke-width="3.2" fill="none"/>'
        '<path d="M22 47c3 7 7 12 7 19M42 47c-3 7-7 12-7 19" stroke="#7A4F00" stroke-width="3.2" fill="none" stroke-dasharray=".8 2.6"/>'
        f'<circle cx="32" cy="28" r="13" fill="{piel_c}"/>'
        f'<circle cx="19.5" cy="29" r="2.5" fill="{piel_c}"/><circle cx="44.5" cy="29" r="2.5" fill="{piel_c}"/>'
        f'{detalle}{encima}'
        '<circle cx="27" cy="29.5" r="1.7" fill="#1B1E29"/><circle cx="37" cy="29.5" r="1.7" fill="#1B1E29"/>'
        f'{ojos}'
        '<circle cx="24.5" cy="33.5" r="2.2" fill="#E8776B" opacity=".28"/><circle cx="39.5" cy="33.5" r="2.2" fill="#E8776B" opacity=".28"/>'
        f'<path d="{sonrisa_d}" stroke="#1B1E29" stroke-width="1.6" fill="none" stroke-linecap="round"/>'
        '</g></svg>')


_STOP_INICIALES = {"de", "del", "la", "las", "el", "los", "en", "y", "con", "para", "e", "a"}


def iniciales(texto):
    """«Taller de confección en Carabayllo» -> «TC»; «Confecciones Rosa» -> «CR». Solo letras, máx. 2."""
    import re
    palabras = [w for w in re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]+", str(texto or "")) if w.lower() not in _STOP_INICIALES]
    return "".join(w[0] for w in palabras[:2]).upper() or "C"


@register.filter(name="iniciales")
def iniciales_filtro(texto):
    return iniciales(texto)


def _glifo_rubro(tipo):
    """Dibujo chico en la vidriera: máquina de coser (taller), tijera (servicio), rollo de tela (tienda)."""
    trazo = 'stroke="#1B1E29" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    if tipo == "proveedor":
        return (f'<g {trazo}><circle cx="20.5" cy="49" r="1.8"/><circle cx="26" cy="49" r="1.8"/>'
                '<path d="M21.8 47.6 27.8 41.8M24.7 47.6 18.7 41.8"/></g>')
    if tipo == "tienda":
        return (f'<g {trazo}><path d="M19.3 44.6h9.4l-.9 6.4h-7.6z" fill="#FFFFFF"/>'
                '<path d="M21.4 44.6v-1.1a2.6 2.6 0 0 1 5.2 0v1.1"/></g>')  # bolsa de compras
    return (f'<g {trazo}><path d="M18 50.3h12M19.6 50.3v-7.3h8.6v3.4M26.9 46.4v2.6"/></g>'
            '<circle cx="21.6" cy="45.8" r="1" fill="#1B1E29"/>')


def _contraste(a, b):
    """Contraste WCAG entre dos colores #RRGGBB."""
    def lum(c):
        canales = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b_ = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in canales]
        return .2126 * r + .7152 * g + .0722 * b_
    claro, oscuro = sorted((lum(a), lum(b)), reverse=True)
    return (claro + .05) / (oscuro + .05)


def _svg_local(semilla, tipo="taller", ini="C", piel="", ropa="", fondo="", accesorio="", sonrisa="", **_):
    """Avatar de un NEGOCIO (Percy 25-11-2026): fachada con toldo, letrero con sus iniciales y su rubro en la vidriera."""
    from django.utils.html import escape
    from sitio.avatar import FACHADA
    h = _hashlib.sha1((semilla or "negocio").encode()).digest()

    def _elegir(valor, por_defecto, total):
        try:
            indice = int(valor)
        except (TypeError, ValueError):
            return por_defecto
        return indice if 0 <= indice < total else por_defecto

    fondo_c = _FONDOS[_elegir(fondo, h[0] % len(_FONDOS), len(_FONDOS))]
    pared = FACHADA[_elegir(piel, h[1] % len(FACHADA), len(FACHADA))]
    toldo = _ROPA[_elegir(ropa, h[3] % len(_ROPA), len(_ROPA))]
    i_letrero = _elegir(accesorio, h[4] % len(_GORRA), len(_GORRA))
    if _GORRA[i_letrero] == toldo:  # council UI: letrero y toldo del mismo color se funden
        i_letrero = (i_letrero + 1) % len(_GORRA)
    letrero = _GORRA[i_letrero]
    if _contraste(pared, fondo_c) < 1.25:  # fachada pastel sobre fondo pastel: se usa el siguiente fondo
        fondo_c = next((f for f in _FONDOS if _contraste(pared, f) >= 1.25), fondo_c)
    letra = "#1B1E29" if i_letrero == 3 else "#FFFFFF"  # mostaza: letra oscura para que se lea
    forma = _elegir(sonrisa, h[7] % 3, 3)
    ini = escape(str(ini or "C")[:2])
    if forma == 0:  # rayas con borde festoneado
        colores = [toldo if i % 2 == 0 else "#FFFFFF" for i in range(6)]
        toldo_svg = ("".join(f'<rect x="{11 + i * 7}" y="29" width="7" height="6" fill="{c}"/>' for i, c in enumerate(colores))
                     + "".join(f'<circle cx="{14.5 + i * 7}" cy="35" r="3.5" fill="{c}"/>' for i, c in enumerate(colores)))
    elif forma == 1:  # liso festoneado
        toldo_svg = (f'<rect x="11" y="29" width="42" height="6" fill="{toldo}"/>'
                     + "".join(f'<circle cx="{14.5 + i * 7}" cy="35" r="3.5" fill="{toldo}"/>' for i in range(6)))
    else:  # ondas: borde ondulado con franja clara
        toldo_svg = (f'<path d="M11 29h42v7.5c-3.5 2-7 2-10.5 0s-7-2-10.5 0-7 2-10.5 0-7-2-10.5 0z" fill="{toldo}"/>'
                     '<rect x="11" y="31" width="42" height="1.6" fill="#FFFFFF" opacity=".55"/>')
    fuente = "'Space Grotesk',system-ui,sans-serif"
    ajuste = ' textLength="30" lengthAdjust="spacingAndGlyphs"' if len(str(ini)) == 2 and str(ini)[0] in "MW" else ""
    return mark_safe(
        '<svg class="av-svg" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">'
        f'<circle cx="32" cy="32" r="32" fill="{fondo_c}"/>'
        '<ellipse cx="32" cy="58" rx="19" ry="2.2" fill="#000000" opacity=".10"/>'
        f'<rect x="12" y="24" width="40" height="33" fill="{pared}" stroke="#1B1E29" stroke-opacity=".22"/>'
        f'<rect x="12" y="10" width="40" height="16" rx="2.5" fill="{letrero}"/>'
        f'<text x="32" y="22.3" text-anchor="middle" font-family="{fuente}" font-size="12.5" font-weight="700" letter-spacing="-.3"'
        f'{ajuste} fill="{letra}">{ini}</text>'
        f'{toldo_svg}'
        '<rect x="16" y="40" width="16" height="12.5" rx="1" fill="#E3F1F8" stroke="#1B1E29" stroke-opacity=".25"/>'
        f'<g class="av-glifo">{_glifo_rubro(tipo)}</g>'
        '<rect x="36" y="40.5" width="11" height="17.5" rx="1" fill="#1B1E29" opacity=".78"/>'
        '<circle cx="44.5" cy="49.5" r=".9" fill="#F0B34A"/>'
        '</svg>')


def opciones_personaje(perfil):
    if not hasattr(perfil, "av_piel"):
        return {}
    return {campo[3:]: str(getattr(perfil, campo, "") or "") for campo in (
        "av_piel", "av_pelo", "av_peinado", "av_ropa", "av_fondo", "av_lentes", "av_genero", "av_sonrisa", "av_accesorio")}


@register.filter
def personaje(perfil):
    """Avatar ilustrado y estable de una ficha (o de un texto). Negocios (taller, servicio, tienda): un local dibujado;
    personas (personal): un personaje (Percy 25-11-2026)."""
    from sitio.avatar import NEGOCIOS
    semilla = getattr(perfil, "slug", None) or str(perfil or "")
    tipo = getattr(perfil, "tipo", "")
    if tipo in NEGOCIOS:
        nombre = getattr(perfil, "titulo_publico", "") or getattr(perfil, "nombre", "")
        return _svg_local(semilla, tipo=tipo, ini=iniciales(nombre), **opciones_personaje(perfil))
    return _svg_personaje(semilla, **opciones_personaje(perfil))


@register.filter
def media_url(ruta):
    """URL pública de un archivo guardado en el almacén (local o Supabase)."""
    from django.core.files.storage import default_storage
    return default_storage.url(ruta) if ruta else ""


@register.filter
def sin_gritos(texto: str) -> str:
    """Council UX 22-11-2026: un anuncio todo en MAYÚSCULAS cuesta leerlo en el celular; se pasa a tipo oración."""
    import re
    texto = str(texto or "")
    letras = [c for c in texto if c.isalpha()]
    if len(letras) < 20 or sum(c.isupper() for c in letras) / len(letras) < 0.7:
        return texto
    return re.sub(r"(^|[.!?¡¿\n]\s*)([a-záéíóúñü])", lambda m: m.group(1) + m.group(2).upper(), texto.lower())


@register.filter
def texto_anuncio(valor):
    """Texto de un anuncio importado: escapado, con saltos de línea y «(oculto)» como «dato oculto» atenuado
    (council UI 19-11-2026: el «(oculto)» crudo parecía un error de datos)."""
    from django.utils.html import escape
    html = escape(sin_gritos(str(valor or ""))).replace("\n", "<br>")
    html = html.replace("(oculto)", '<span class="oculto">dato oculto</span>')
    return mark_safe(html)


# Percy 19-11-2026: en una tienda cada publicación es un producto en venta («Catálogo»): nombre y precio del texto.
import re as _re

# council 19-11-2026: solo «precio N», «S/ N» o «N soles» (no «motor a 220 voltios», «a 50 metros»), en ese orden
# Claude 29-11-2026: Marketplace escribe «S/1.800» (un dígito y miles con punto); antes quedaba sin precio
_NUM = r"(\d{1,3}(?:[.,]\d{3})+|\d{2,5})"
_RE_PRECIOS = [_re.compile(r"\bprecio[\s.:]*(?:de\s*|es\s*|s/\.?\s*)?" + _NUM, _re.I),
               _re.compile(r"s/\.?\s*" + _NUM, _re.I),
               _re.compile(r"\b" + _NUM + r"\s*soles\b", _re.I)]
_RE_INICIO = _re.compile(r"^\W*(?:(?:por\s+)?ocasi[oó]n\s*)?(?:venta\s+de|vendo(?:\s+mi)?|se\s+vende[n]?|remato|ofrezco)\s+", _re.I)
_RE_CORTE = _re.compile(r"\s*(?:\bprecio\b|\bse\s+vende\b|\bsi\s+la\s+desea\b|\binformaci[oó]n\b|\binfo\b|\binf\b|\bllamar\b|\bwhats?app\b|\(oculto\)|s/|\d{2,5}\s*soles"
                        r"|[,.;:!/\n])", _re.I)


@register.filter
def precio_venta(texto):
    """«precio 1700 soles» → Decimal 1700 (para |soles); None si no dice precio."""
    m = next((x for x in (r.search(str(texto or "")) for r in _RE_PRECIOS) if x), None)
    if not m:
        return None
    try:
        valor = Decimal(m.group(1).replace(",", "").replace(".", ""))
    except InvalidOperation:
        return None
    return valor if 20 <= valor <= 200000 else None


@register.filter
def producto_venta(texto):
    """«VENTA de RECUBRIDORA ZOJE X OCASION con motor… precio» → «Recubridora zoje x ocasion con motor»."""
    t = _RE_INICIO.sub("", str(texto or "").strip())
    m = _RE_CORTE.search(t)
    t = (t[:m.start()] if m and m.start() > 6 else t).strip(" -")
    if sum(c.isupper() for c in t) > sum(c.islower() for c in t):  # todo en mayúsculas: se baja
        t = t.lower()
    t = _re.sub(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", lambda x: x.group(0).lower(), t)  # «CORTADORA ESDA de 10…» (marcas cortas quedan)
    t = t[:52].rsplit(" ", 1)[0] if len(t) > 52 else t
    t = _re.sub(r"(?:\s+(?:y|con|de|del|a|x|en|el|la|para|por|se))+$", "", t, flags=_re.I)
    return (t[:1].upper() + t[1:]) if len(t) >= 4 else ""


class _CapturarNode(template.Node):
    child_nodelists = ("nodelist",)  # así {% extends %} encuentra los {% block %} de adentro y los reemplaza

    def __init__(self, nodelist, var):
        self.nodelist, self.var = nodelist, var

    def render(self, context):
        context[self.var] = " ".join(self.nodelist.render(context).split())
        return ""


@register.tag
def capturar(parser, token):
    """{% capturar var %}…{% endcapturar %}: guarda lo que se renderiza (con sus {% block %}) para usarlo varias
    veces. Council marca 22-11-2026: el og:title y la og:description salen del mismo título y descripción de la página."""
    _, var = token.split_contents()
    nodelist = parser.parse(("endcapturar",))
    parser.delete_first_token()
    return _CapturarNode(nodelist, var)


@register.filter
def foto_anuncio(perfil, sin_foto_ajena=False):
    """Foto del anuncio público de la ficha, salvo en la portada (council marca 22-11-2026: las fotos importadas traen
    marcas de agua de otros; allí va el mosaico de la marca y la foto queda dentro de la ficha, con su fuente)."""
    return "" if sin_foto_ajena else perfil.portada_anuncio


@register.filter
def miles(valor):
    """Cantidades como los montos: 2,208 (embudo 24-11-2026)."""
    try:
        return f"{int(valor):,}"
    except (TypeError, ValueError):
        return valor


@register.filter
def split(valor, sep=","):
    """"a,b"|split:"," → ["a", "b"] (para listas fijas en plantillas)."""
    return str(valor).split(sep)


@register.filter
def titulo_eco(titulo, detalle) -> bool:
    """Claude 27-11-2026 (Percy: lead «como en Hipertex»): True si el título solo repite el comienzo del texto
    (aviso importado: título = primeras palabras + «…»). Así no se muestra dos veces lo mismo."""
    import re
    def plano(t):
        return re.sub(r"[^a-z0-9ñáéíóúü]+", " ", str(t or "").lower()).strip()
    t, d = plano(str(titulo or "").rstrip("…. ")), plano(detalle)
    return bool(t) and d.startswith(t[: max(12, len(t) - 3)])


@register.simple_tag(takes_context=True)
def texto_facebook(context, perfil):
    """Percy 01-12-2026: el mensaje que el botón de Facebook copia y lleva a Messenger (mismo texto que el servidor)."""
    from directorio.contacto import texto_facebook as _texto
    request = context.get("request")
    return _texto(perfil, getattr(request, "user", None))


@register.filter
def fotos_tipo(perfil, clave):
    """Fotos de la ficha de un tipo («local», «trabajando», «muestras»…). Claude 07-12-2026."""
    try:
        return perfil.fotos_de(clave)
    except Exception:  # noqa: BLE001 - un filtro nunca rompe la ficha
        return []


# council 07-12-2026 (avisos en celular): fecha corta y relativa («hace 2 h», «ayer», «3 dic»); la exacta va en title
@register.filter
def hace(fecha):
    from django.utils import timezone
    if not fecha:
        return ""
    ahora = timezone.now()
    s = (ahora - fecha).total_seconds()
    if s < 60:
        return "recién"
    if s < 3600:
        return f"hace {int(s // 60)} min"
    if s < 86400:
        return f"hace {int(s // 3600)} h"
    if s < 172800:
        return "ayer"
    if s < 7 * 86400:
        return f"hace {int(s // 86400)} días"
    meses = "ene feb mar abr may jun jul ago sep oct nov dic".split()
    local = timezone.localtime(fecha)
    txt = f"{local.day} {meses[local.month - 1]}"
    return txt if local.year == timezone.localtime(ahora).year else f"{txt} {local.year}"


# texto de relleno de los importados: no se muestra en la lista (la foto ya lo dice)
@register.filter
def es_relleno(texto):
    t = str(texto or "").strip().rstrip(".").lower()
    return not t or t == "mira la foto del anuncio"


# Claude 08-12-2026 (rediseño denim aprobado por Percy): foto de portada de la tarjeta según el oficio.
# Taller, servicio y tienda: primero su local, luego trabajos y máquinas. Maquinista: primero sus trabajos.
_ORDEN_FOTOS = {"maquinista": ("trabajos", "maquinas", "local")}


@register.filter
def foto_portada(perfil):
    fotos = list(perfil.fotos.all())  # ya viene con prefetch en las listas
    if not fotos:
        return None
    orden = _ORDEN_FOTOS.get(perfil.tipo, ("local", "trabajos", "maquinas"))
    return min(fotos, key=lambda f: (orden.index(f.tipo) if f.tipo in orden else 9, f.orden if hasattr(f, "orden") else 0, f.pk))


@register.filter
def dibujo_oficio(perfil):
    """Qué dibujo va en la tela cuando la ficha no tiene foto."""
    if perfil.tipo == "maquinista":
        return "recta"
    if perfil.tipo == "proveedor":
        return "bordado"
    if perfil.tipo == "tienda":
        return "tienda"
    prenda = (perfil.prendas.all()[0].nombre.lower() if perfil.prendas.all() else "")
    if any(x in prenda for x in ("jean", "pantal", "jogger", "short")):
        return "jean"
    return "polo"


# Claude 08-12-2026 (armado): los íconos de operación vienen sin «ph-» y varios no están en el recorte de Phosphor
# del sitio; sin esto quedaba un hueco en blanco. Se usa la aguja cuando el ícono no existe.
_PH_CSS = None


@register.filter
def icono_op(nombre):
    global _PH_CSS
    if _PH_CSS is None:
        try:
            from django.contrib.staticfiles import finders
            ruta = finders.find("vendor/phosphor/phosphor.css")
            _PH_CSS = open(ruta, encoding="utf-8").read() if ruta else ""
        except Exception:
            _PH_CSS = ""
    n = str(nombre or "").strip()
    n = n[3:] if n.startswith("ph-") else n
    if n and (f".ph-{n}:" in _PH_CSS or f".ph-{n}," in _PH_CSS):
        return f"ph-{n}"
    return "ph-needle"


@register.filter
def es_admin(valor):
    """True si la ficha (o la cuenta) es de un administrador de ChambaTex. Percy 14-12-2026: el admin debe ser notorio.
    Los ids se guardan 5 min en caché para no consultar por cada tarjeta."""
    from django.core.cache import cache
    from cuentas.models import Usuario

    if valor is None:
        return False
    ids = cache.get("ids_admin")
    if ids is None:
        ids = set(Usuario.objects.filter(is_superuser=True, is_active=True).values_list("id", flat=True))
        cache.set("ids_admin", ids, 300)
    if hasattr(valor, "dueno_id"):  # una ficha: solo cuenta su dueño (un id de ficha no es un id de usuario)
        uid = valor.dueno_id
    elif isinstance(valor, Usuario):
        uid = valor.pk
    else:
        return False
    return uid is not None and uid in ids
