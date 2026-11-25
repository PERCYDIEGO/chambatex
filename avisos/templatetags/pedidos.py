"""Filtros de los pedidos de clientes (resumen anónimo). Council 25-11-2026: nada que permita hallar el post."""
from django import template
from django.utils import timezone

register = template.Library()


@register.filter
def hace(fecha):
    """Solo «hoy», «ayer» o «hace unos días»: con «hace 3 h» se encontraba el post en el grupo (y a la persona)."""
    if not fecha:
        return ""
    dias = (timezone.localdate() - timezone.localtime(fecha).date()).days
    return "hoy" if dias <= 0 else "ayer" if dias == 1 else "hace unos días"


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
