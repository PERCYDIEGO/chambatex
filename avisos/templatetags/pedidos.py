"""Filtros de los pedidos de clientes vistos en grupos."""
from django import template
from django.utils import timezone

register = template.Library()

# Percy 28-12-2026: iconos por tipo de prenda en clientes (en vez de polo por defecto)
ICONOS_PRENDA = {
    "polo": "ph-shirt",
    "shorts": "ph-pants",
    "falda": "ph-skirt",
    "ropa de baño": "ph-swimsuit",
    "gorra": "ph-cap",
    "manga corta": "ph-t-shirt",
    "manga larga": "ph-shirt-fill",
    "vestido": "ph-dress",
    "camisa": "ph-shirt",
    "pantalón": "ph-pants",
    "blusa": "ph-blouse",
    "suéter": "ph-sweater",
    "jeans": "ph-pants",
    "pantufla": "ph-shoe",
}


@register.filter
def icono_prenda(nombre):
    """Icono Phosphor por tipo de prenda. Si no existe, usa polo por defecto."""
    return ICONOS_PRENDA.get(nombre.lower(), "ph-t-shirt")


@register.filter
def hace(fecha):
    """«hace 3 h», «ayer», «hace 4 días». Percy («los 3»): el enlace ya lleva al post, así que la hora exacta no
    descubre nada nuevo y es lo que el taller necesita para llegar primero."""
    if not fecha:
        return ""
    horas = (timezone.now() - fecha).total_seconds() / 3600
    if horas < 1:
        return "hace un rato"
    if horas < 24:
        return f"hace {int(horas)} h"
    dias = (timezone.localdate() - timezone.localtime(fecha).date()).days
    return "ayer" if dias <= 1 else f"hace {dias} días"


@register.filter
def miles(n):
    """1200 → «1,200»."""
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return n


@register.filter
def rango_cantidad(n):
    """La cantidad en rangos, no exacta (council de privacidad)."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "No dijo cuántas"
    if n < 300:
        return "Menos de 300 prendas"
    if n <= 1000:
        return "300 a 1,000 prendas"
    return "Más de 1,000 prendas"
