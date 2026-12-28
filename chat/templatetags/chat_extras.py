from copy import copy
from mimetypes import guess_type
from os.path import basename, splitext

from django import template
from django.utils import timezone
from django.utils.formats import date_format

from chat.grupo import grupo_disponible
from chat.servicios import nombre_de

register = template.Library()
register.simple_tag(grupo_disponible)

MIME_ADJUNTOS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
}


@register.filter
def color_avatar_grupo(usuario_id):
    colores = ("#8A4B2A", "#22693F", "#5B3A82", "#1F6275")
    return colores[(usuario_id or 0) % len(colores)]


@register.filter
def nombre_chat(usuario):
    """Nombre de la otra persona en el chat: nunca «Tú» (council UX 25-11-2026)."""
    return nombre_de(usuario)


@register.filter
def avatar_chat(perfil, nombre_publico):
    """Usa el nombre público del chat también en el avatar de la ficha."""
    if perfil.nombre != nombre_publico:
        perfil = copy(perfil)
        perfil.nombre = nombre_publico
    return perfil


def mime_adjunto_chat(nombre):
    """Los formatos que recibe el chat no dependen del registro MIME del sistema."""
    extension = splitext(nombre)[1].lower()
    return MIME_ADJUNTOS.get(extension) or guess_type(nombre)[0] or "application/octet-stream"


@register.filter
def tipo_adjunto_chat(archivo):
    tipo = mime_adjunto_chat(archivo.name)
    if tipo == "application/pdf":
        return "pdf"
    if tipo.startswith("image/"):
        return "imagen"
    return "archivo"


@register.filter
def nombre_adjunto_chat(mensaje):
    return mensaje.adjunto_nombre or basename(mensaje.adjunto.name)


@register.filter
def dia_chat(momento):
    """Separador de día en la conversación (Claude 27-11-2026): «Hoy», «Ayer», «lun 24 nov» o «24 nov 2025»."""
    if not momento:
        return ""
    dia = timezone.localtime(momento).date()
    hoy = timezone.localdate()
    if dia == hoy:
        return "Hoy"
    if (hoy - dia).days == 1:
        return "Ayer"
    if dia.year == hoy.year:
        return date_format(dia, "D j M").lower()
    return date_format(dia, "j M Y").lower()


@register.filter
def fecha_bandeja(momento):
    """Hora local, «Ayer», día de la semana o fecha corta para el último mensaje."""
    if not momento:
        return ""
    momento = timezone.localtime(momento)
    dias = (timezone.localdate() - momento.date()).days
    if dias == 0:
        return date_format(momento, "H:i")
    if dias == 1:
        return "Ayer"
    if 1 < dias < 7:
        return date_format(momento, "l").capitalize()
    return date_format(momento, "d/m")


@register.filter
def iniciales_chat(usuario):
    nombre = nombre_de(usuario) or "?"
    partes = [p for p in nombre.split() if p[:1].isalpha()]
    return ("".join(p[0] for p in partes[:2]) or nombre[:1]).upper()
