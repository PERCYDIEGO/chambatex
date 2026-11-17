from decimal import Decimal, InvalidOperation

from django import template
from django.utils.safestring import mark_safe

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
def url_sin_valor(context, clave, valor):
    """Quita un valor de un filtro de varios valores (?zona=a&zona=b)."""
    q = context["request"].GET.copy()
    valores = [v for v in q.getlist(clave) if v != str(valor)]
    q.setlist(clave, valores)
    q.pop("pagina", None)
    return "?" + q.urlencode() if q else "?"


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
MATIZ_TIPO = {"taller": 230, "proveedor": 186, "maquinista": 28, "tienda": 8}
ICONO_TIPO = {"taller": "ph-t-shirt", "proveedor": "ph-wrench", "maquinista": "ph-user", "tienda": "ph-package"}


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
            return ICONO_PRENDA.get(p.slug, "ph-t-shirt") if p else "ph-t-shirt"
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
