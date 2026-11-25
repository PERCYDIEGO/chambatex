from django.db.models import Count, Max, Q
from django.utils import timezone

from .models import Bloqueo, Conversacion, Participante


def conversaciones_de(usuario):
    return (Conversacion.objects.filter(participantes__usuario=usuario, activa=True)
            .annotate(ult_msg=Max("mensajes__creado"), n_msgs=Count("mensajes", filter=Q(mensajes__oculto=False), distinct=True))
            .prefetch_related("participantes__usuario", "aviso", "perfil")
            .order_by("-ult_msg", "-actualizado"))


def obtener_o_crear_directa(usuario, otro, aviso=None, perfil=None):
    bloqueado = Bloqueo.objects.filter(
        Q(bloqueador=usuario, bloqueado=otro) | Q(bloqueador=otro, bloqueado=usuario)
    ).exists()
    if bloqueado:
        return None, False, "No se puede iniciar chat con este usuario."
    # Directa = exactamente estos 2. Se filtra por subconsultas para que los JOIN no inflen el conteo.
    de_usuario = Participante.objects.filter(usuario=usuario).values("conversacion_id")
    de_otro = Participante.objects.filter(usuario=otro).values("conversacion_id")
    qs = (Conversacion.objects.filter(tipo=Conversacion.Tipo.DIRECTA, activa=True, id__in=de_usuario)
          .filter(id__in=de_otro, aviso=aviso, perfil=perfil))
    conv = qs.annotate(n=Count("participantes", distinct=True)).filter(n=2).order_by("id").first()
    if conv:
        return conv, False, None
    conv = Conversacion.objects.create(tipo=Conversacion.Tipo.DIRECTA, aviso=aviso, perfil=perfil, creado_por=usuario)
    Participante.objects.bulk_create([Participante(conversacion=conv, usuario=usuario), Participante(conversacion=conv, usuario=otro)])
    return conv, True, None


def hay_bloqueo(conv, usuario):
    """Bloqueo en cualquier sentido entre el usuario y los demás participantes."""
    otros = conv.participantes.exclude(usuario=usuario).values("usuario")
    return Bloqueo.objects.filter(Q(bloqueador=usuario, bloqueado__in=otros) | Q(bloqueador__in=otros, bloqueado=usuario)).exists()


def marcar_leido(conv, usuario):
    Participante.objects.filter(conversacion=conv, usuario=usuario).update(ultimo_leido=timezone.now())
