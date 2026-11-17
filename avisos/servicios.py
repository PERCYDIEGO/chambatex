"""Reglas de planes, cupos y pagos (probadas en tests/test_avisos.py)."""
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import Aviso, Pago, Plan, Suscripcion


@dataclass
class Cupo:
    puede: bool
    suscripcion: Suscripcion | None = None
    texto: str = ""
    dias_aviso: int = 15


def plan_gratis() -> Plan:
    return Plan.objects.filter(precio=0, activo=True).order_by("orden").first()


def suscripciones_vigentes(usuario):
    ahora = timezone.now()
    return (Suscripcion.objects.filter(usuario=usuario)
            .filter(Q(vence__isnull=True) | Q(vence__gt=ahora))
            .filter(Q(avisos_restantes__isnull=True) | Q(avisos_restantes__gt=0))
            .select_related("plan"))


def cupo(usuario) -> Cupo:
    """Primero usa el plan ilimitado, luego un paquete de avisos y al final el aviso gratis."""
    vigentes = list(suscripciones_vigentes(usuario))
    ilimitado = next((s for s in vigentes if s.avisos_restantes is None), None)
    if ilimitado:
        return Cupo(True, ilimitado, "Plan ilimitado activo", ilimitado.plan.dias_aviso)
    paquete = min((s for s in vigentes), key=lambda s: (s.vence or timezone.now() + timedelta(days=3650)), default=None)
    if paquete:
        return Cupo(True, paquete, f"Te quedan {paquete.avisos_restantes} avisos de tu paquete", paquete.plan.dias_aviso)
    gratis = plan_gratis()
    limite = (gratis.avisos or 1) if gratis else 1
    usados = Aviso.vigentes().filter(autor=usuario, suscripcion__isnull=True).count()
    if usados < limite:
        return Cupo(True, None, "Tienes 1 aviso gratis disponible", gratis.dias_aviso if gratis else 15)
    return Cupo(False, None, "Ya tienes tu aviso gratis publicado. Cuando venza o lo pauses, puedes publicar otro gratis.")


@transaction.atomic
def publicar(usuario, **datos) -> Aviso:
    # bloquea la fila del usuario: dos envíos al mismo tiempo no pueden usar el mismo cupo gratis
    usuario._meta.model.objects.select_for_update().filter(pk=usuario.pk).first()  # request.user es un SimpleLazyObject: type() no sirve
    c = cupo(usuario)
    if not c.puede:
        raise PermissionError(c.texto)
    if c.suscripcion and c.suscripcion.avisos_restantes is not None:
        actualizadas = Suscripcion.objects.filter(pk=c.suscripcion.pk, avisos_restantes__gt=0).update(
            avisos_restantes=F("avisos_restantes") - 1)
        if not actualizadas:  # otro aviso se publicó al mismo tiempo y gastó el último
            raise PermissionError("Se acabaron los avisos de tu paquete.")
    return Aviso.objects.create(autor=usuario, suscripcion=c.suscripcion,
                                vence=timezone.now() + timedelta(days=c.dias_aviso), **datos)


@transaction.atomic
def aprobar_pago(pago: Pago, admin=None) -> Suscripcion:
    pago = Pago.objects.select_for_update().select_related("plan", "usuario").get(pk=pago.pk)
    if pago.estado == Pago.Estado.APROBADO and pago.suscripcion_id:
        return pago.suscripcion
    plan, ahora = pago.plan, timezone.now()
    vence = ahora + timedelta(days=plan.dias) if plan.dias else None
    # si ya tiene un ilimitado vigente, el nuevo mes se suma al final
    if plan.avisos is None and plan.dias:
        actual = suscripciones_vigentes(pago.usuario).filter(avisos_restantes__isnull=True).order_by("-vence").first()
        if actual and actual.vence:
            vence = actual.vence + timedelta(days=plan.dias)
    sus = Suscripcion.objects.create(usuario=pago.usuario, plan=plan, avisos_restantes=plan.avisos, vence=vence)
    pago.estado, pago.suscripcion, pago.revisado_por, pago.revisado_en = Pago.Estado.APROBADO, sus, admin, ahora
    pago.save(update_fields=["estado", "suscripcion", "revisado_por", "revisado_en"])
    if plan.dias_destacado:
        pago.usuario.perfiles.update(destacado_hasta=ahora + timedelta(days=plan.dias_destacado))
    return sus


def rechazar_pago(pago: Pago, admin=None, nota="") -> None:
    Pago.objects.filter(pk=pago.pk, estado=Pago.Estado.PENDIENTE).update(
        estado=Pago.Estado.RECHAZADO, revisado_por=admin, revisado_en=timezone.now(), nota=nota[:200])
