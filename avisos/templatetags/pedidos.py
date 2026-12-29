"""Filtros de los pedidos de clientes vistos en grupos."""
from django import template
from django.utils import timezone
from django.utils.safestring import mark_safe

register = template.Library()

# Percy 28-12-2026: cada pedido sin foto lleva el ícono de SU prenda, no un polo para todos. Los nombres son los que
# escribe el monitor (detalles.py › PRENDAS). La fuente de íconos no trae short, falda ni ropa de baño: van dibujados.
DIBUJOS = {
    "short": '<path d="M56 48h144l20 128a8 8 0 0 1-8 8h-60a8 8 0 0 1-8-7l-16-73-16 73a8 8 0 0 1-8 7H44a8 8 0 0 1-8-8Z"/>'
             '<path d="M51 80h154M128 48v56"/>',
    "falda": '<path d="M80 40h96l44 152a8 8 0 0 1-5 9c-54 20-120 20-174 0a8 8 0 0 1-5-9Z"/><path d="M71 72h114M104 104l-14 98M152 104l14 98"/>',
    "bano": '<path d="M36 64h184M56 64c0 32 12 48 32 48s32-16 40-48c8 32 20 48 40 48s32-16 32-48M48 152h160c-4 32-44 32-60 64h-40c-16-32-56-32-60-64Z"/>',
}
ICONOS = {
    "polos": "ph-t-shirt", "poleras/hoodies": "ph-hoodie", "buzos": "ph-person-simple-run", "casacas": "ph-hoodie",
    "jeans": "ph-pants", "pantalones": "ph-pants", "shorts": "short", "camisas": "ph-shirt-folded",
    "blusas": "ph-shirt-folded", "vestidos": "ph-dress", "faldas": "falda", "ropa de baño": "bano",
    "uniformes": "ph-briefcase", "lencería": "ph-heart", "deportiva": "ph-person-simple-run", "bebé/niños": "ph-baby",
    "chompas/tejido": "ph-spiral", "gorras/accesorios": "ph-baseball-cap",
}
RASGOS = ("deportiva", "bebé/niños")  # dicen cómo es la prenda, no cuál: solo si no hay otra


@register.filter
def icono_pedido(pedido):
    """El ícono de la primera prenda que pide el cliente; si solo pide un servicio (corte, confección), una aguja."""
    suyas = [p for p in pedido.lista_prendas if p in ICONOS]
    icono = ICONOS[min(suyas, key=lambda p: p in RASGOS)] if suyas else "ph-needle"
    if icono in DIBUJOS:
        return mark_safe('<svg class="ico-prenda" viewBox="0 0 256 256" fill="none" stroke="currentColor" stroke-width="16" '
                         f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{DIBUJOS[icono]}</svg>')
    return mark_safe(f'<i class="ph {icono}" aria-hidden="true"></i>')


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
