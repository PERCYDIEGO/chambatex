"""Filtros de los pedidos de clientes vistos en grupos."""
from django import template
from django.utils import timezone

register = template.Library()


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
