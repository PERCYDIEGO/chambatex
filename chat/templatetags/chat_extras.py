from django import template

from chat.servicios import nombre_de

register = template.Library()


@register.filter
def nombre_chat(usuario):
    """Nombre de la otra persona en el chat: nunca «Tú» (council UX 25-11-2026)."""
    return nombre_de(usuario)
