from django.db.models import Count, Max, Q
from django.utils import timezone

from .models import Bloqueo, Conversacion, Participante


def conversaciones_de(usuario):
    return (Conversacion.objects.filter(participantes__usuario=usuario, activa=True)
            .annotate(ult_msg=Max("mensajes__creado"), n_msgs=Count("mensajes", filter=Q(mensajes__oculto=False)))
            .prefetch_related("participantes__usuario", "aviso", "perfil")
            .order_by("-ult_msg", "-actualizado"))


def obtener_o_crear_directa(usuario, otro, aviso=None, perfil=None):
    bloqueado = Bloqueo.objects.filter(
        Q(bloqueador=usuario, bloqueado=otro) | Q(bloqueador=otro, bloqueado=usuario)
    ).exists()
    if bloqueado:
        return None, False, "No se puede iniciar chat con este usuario."
    qs = Conversacion.objects.filter(tipo=Conversacion.Tipo.DIRECTA, activa=True, participantes__usuario=usuario)
    qs = qs.filter(participantes__usuario=otro)
    if aviso:
        qs = qs.filter(aviso=aviso)
    if perfil:
        qs = qs.filter(perfil=perfil)
    conv = qs.annotate(n=Count("participantes")).filter(n=2).first()
    if conv:
        return conv, False, None
    conv = Conversacion.objects.create(tipo=Conversacion.Tipo.DIRECTA, aviso=aviso, perfil=perfil, creado_por=usuario)
    Participante.objects.bulk_create([Participante(conversacion=conv, usuario=usuario), Participante(conversacion=conv, usuario=otro)])
    return conv, True, None


def marcar_leido(conv, usuario):
    Participante.objects.filter(conversacion=conv, usuario=usuario).update(ultimo_leido=timezone.now())
