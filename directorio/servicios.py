"""Reglas del directorio que no dependen de la pantalla (se prueban en tests)."""
from django.db import transaction
from django.utils import timezone

from cuentas.models import hash_celular

from .models import Perfil, Reclamo


@transaction.atomic
def reclamar(perfil: Perfil, usuario, prueba=None, mensaje="") -> Reclamo:
    """Si el celular verificado coincide con el de los anuncios públicos, la ficha
    pasa al usuario al instante; si no, queda para revisión manual."""
    perfil = Perfil.objects.select_for_update().get(pk=perfil.pk)
    if perfil.reclamado:
        raise ValueError("Esta ficha ya tiene dueño.")
    coincide = bool(perfil.celular_huella) and usuario.celular_verificado and perfil.celular_huella == hash_celular(usuario.celular)
    reclamo = Reclamo.objects.create(perfil=perfil, usuario=usuario, prueba=prueba or "", mensaje=mensaje[:300])
    if coincide:
        aprobar(reclamo, automatico=True)
    return reclamo


@transaction.atomic
def aprobar(reclamo: Reclamo, automatico=False) -> None:
    perfil = Perfil.objects.select_for_update().get(pk=reclamo.perfil_id)
    if perfil.reclamado and perfil.dueno_id != reclamo.usuario_id:
        raise ValueError("La ficha ya pasó a otra persona.")
    perfil.dueno = reclamo.usuario
    perfil.verificado = reclamo.usuario.celular_verificado
    perfil.save(update_fields=["dueno", "verificado", "actualizado"])
    reclamo.estado, reclamo.automatico, reclamo.revisado_en = Reclamo.Estado.APROBADO, automatico, timezone.now()
    reclamo.save(update_fields=["estado", "automatico", "revisado_en"])
    Reclamo.objects.filter(perfil=perfil, estado=Reclamo.Estado.PENDIENTE).exclude(pk=reclamo.pk).update(
        estado=Reclamo.Estado.RECHAZADO, revisado_en=timezone.now())
