"""Reglas de planes, cupos y pagos (probadas en tests/test_avisos.py)."""
from dataclasses import dataclass
from datetime import date, timedelta
import logging

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from sitio.limites import sin_limite
from sitio.models import Beneficio

from .models import Aviso, Pago, Plan, Suscripcion


log = logging.getLogger(__name__)


def _anunciar_en_grupo(aviso):
    try:
        with transaction.atomic():
            from chat.grupo import anunciar
            anunciar(aviso)
    except Exception:
        log.exception("No se pudo anunciar el aviso %s en el grupo", aviso.pk)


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
    """Primero usa el plan ilimitado, luego un paquete de avisos y al final el aviso gratis.
    El superusuario publica sin límite y sin gastar planes (Percy 25-11-2026)."""
    if sin_limite(usuario):
        return Cupo(True, None, "Sin límite: eres administrador", 30)
    vigentes = list(suscripciones_vigentes(usuario))
    ilimitado = next((s for s in vigentes if s.avisos_restantes is None), None)
    if ilimitado:
        if ilimitado.es_prueba:  # council 29-11: «Plan ilimitado activo» chocaba con el tope de 3 clientes de la prueba
            hasta = timezone.localtime(ilimitado.vence).strftime("%d/%m") if ilimitado.vence else ""
            return Cupo(True, ilimitado, f"Prueba gratis hasta el {hasta}: avisos sin límite y 3 clientes por semana",
                        ilimitado.plan.dias_aviso)
        return Cupo(True, ilimitado, "Plan ilimitado activo", ilimitado.plan.dias_aviso)
    paquete = min((s for s in vigentes), key=lambda s: (s.vence or timezone.now() + timedelta(days=3650)), default=None)
    if paquete:
        return Cupo(True, paquete, f"Te quedan {paquete.avisos_restantes} avisos de tu paquete", paquete.plan.dias_aviso)
    oferta = Beneficio.disponibles(usuario, Beneficio.Tipo.AVISOS)
    if oferta:
        return Cupo(True, None, f"Te quedan {oferta} avisos de tus ofertas", 15)
    gratis = plan_gratis()
    limite = (gratis.avisos or 1) if gratis else 1
    usados = Aviso.vigentes().filter(autor=usuario, suscripcion__isnull=True, beneficio__isnull=True).count()
    # el aviso que dejó escrito en el alta (espera a que confirme el celular) también usa el cupo gratis (27-11-2026)
    usados += Aviso.objects.filter(autor=usuario, suscripcion__isnull=True, beneficio__isnull=True,
                                   estado=Aviso.Estado.ESPERA).count()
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
    beneficio = None
    if c.suscripcion is None:
        beneficio = Beneficio.consumir(usuario, Beneficio.Tipo.AVISOS)
    ahora = timezone.now()
    aviso = Aviso.objects.create(autor=usuario, suscripcion=c.suscripcion, beneficio=beneficio, creado=ahora,
                                 vence=ahora + timedelta(days=c.dias_aviso), **datos)
    _anunciar_en_grupo(aviso)
    return aviso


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
    from .alertas import PLAN_ALERTA, alerta_vigente
    if plan.codigo == PLAN_ALERTA and plan.dias and (actual := alerta_vigente(pago.usuario)):
        vence = actual.vence + timedelta(days=plan.dias)  # renovó antes de que venza: no pierde días
    anterior = Suscripcion.objects.filter(usuario=pago.usuario, plan=plan).exclude(lista="").order_by("-vence").first()
    sus = Suscripcion.objects.create(usuario=pago.usuario, plan=plan, avisos_restantes=plan.avisos, vence=vence,
                                     lista=anterior.lista if anterior else "")  # sigue en su lista de WhatsApp
    pago.estado, pago.suscripcion, pago.revisado_por, pago.revisado_en = Pago.Estado.APROBADO, sus, admin, ahora
    pago.save(update_fields=["estado", "suscripcion", "revisado_por", "revisado_en"])
    if plan.dias_destacado:
        hasta = ahora + timedelta(days=plan.dias_destacado)
        # no acorta un destacado más largo (p. ej. el de la prueba gratis o un mes ya pagado)
        pago.usuario.perfiles.filter(Q(destacado_hasta__isnull=True) | Q(destacado_hasta__lt=hasta)).update(destacado_hasta=hasta)
    return sus


def notificar_pago_pendiente(pago: Pago) -> None:
    from sitio.notificaciones import avisar_telegram, enlace_admin
    texto = (
        "Nuevo pago por revisar en ChambaTex\n"
        f"Plan: {pago.plan.nombre} · S/ {pago.monto:,.2f} · {pago.get_metodo_display()}\n"
        f"Revisar y aprobar: {enlace_admin('avisos', 'pago', pago.pk)}"
    )
    transaction.on_commit(lambda: avisar_telegram(texto))


# ---------- Embudo 24-11-2026 (docs/PLAN_EMBUDO.md): prueba gratis y estadísticas ----------

def ficha_completa(perfil) -> bool:
    """Para la prueba gratis: la ficha tiene foto (avatar o fotos) o descripción."""
    return bool(perfil and (perfil.descripcion.strip() or perfil.avatar or perfil.fotos.exists()))


def plan_prueba() -> Plan | None:
    """La prueba es del plan completo: el ilimitado pagado (sin límite de avisos)."""
    return Plan.objects.filter(activo=True, precio__gt=0, avisos__isnull=True).order_by("-precio").first()


def prueba(usuario) -> Suscripcion | None:
    """La prueba gratis de esta cuenta (vigente o ya terminada), si la tuvo."""
    return Suscripcion.objects.filter(usuario=usuario, es_prueba=True).select_related("plan").order_by("-creado").first()


@transaction.atomic
def iniciar_prueba(perfil, request=None) -> Suscripcion | None:
    """Da la prueba gratis si corresponde: ficha con dueño y completa, nunca usada por esa ficha ni por esa cuenta
    (una cuenta = un celular), y sin plan pagado vigente. Devuelve la suscripción creada o None."""
    from directorio.models import Perfil
    from sitio.models import Configuracion
    dias = Configuracion.actual().dias_prueba
    usuario = perfil.dueno if perfil else None
    if not dias or not usuario or usuario.is_staff or not ficha_completa(perfil):
        return None
    perfil = Perfil.objects.select_for_update().get(pk=perfil.pk)  # dos guardados a la vez no dan dos pruebas
    if perfil.prueba_usada or prueba(usuario) or suscripciones_vigentes(usuario).exists():
        return None
    if prueba_usada_en_dispositivo(request, usuario):  # otra cuenta de este navegador ya tuvo su prueba
        return None
    plan = plan_prueba()
    if not plan:
        return None
    ahora = timezone.now()
    sus = Suscripcion.objects.create(usuario=usuario, plan=plan, avisos_restantes=None, es_prueba=True,
                                     creado=ahora, vence=ahora + timedelta(days=dias))
    hasta = sus.vence
    Perfil.objects.filter(pk=perfil.pk).update(prueba_usada=ahora)
    usuario.perfiles.filter(Q(destacado_hasta__isnull=True) | Q(destacado_hasta__lt=hasta)).update(destacado_hasta=hasta)
    return sus


def tiene_estadisticas(usuario) -> bool:
    """Ve el detalle de sus estadísticas: plan vigente con estadísticas (incluye la prueba gratis)."""
    return sin_limite(usuario) or suscripciones_vigentes(usuario).filter(plan__con_estadisticas=True).exists()


def plan_pagado_vigente(usuario) -> bool:
    return sin_limite(usuario) or suscripciones_vigentes(usuario).filter(es_prueba=False, plan__precio__gt=0).exists()


def rechazar_pago(pago: Pago, admin=None, nota="") -> None:
    Pago.objects.filter(pk=pago.pk, estado=Pago.Estado.PENDIENTE).update(
        estado=Pago.Estado.RECHAZADO, revisado_por=admin, revisado_en=timezone.now(), nota=nota[:200])


# ---------- Fugas de cobro (Percy 25-11-2026: «corrige todo») ----------

ROLES_PEDIDOS = ("taller", "proveedor")  # a los clientes que buscan taller solo les escribe quien confecciona
# Clientes nuevos por 7 días corridos (council negocio 25-11: solo Ilimitado los abre todos; el paquete de S/ 10 dura
# 180 días y no puede competir con el mensual; la prueba tiene tope porque se repite con cuentas nuevas).
PEDIDOS_GRATIS_SEMANA = 1
PEDIDOS_SEMANA_PAQUETE = 3  # paquete de avisos, prueba gratis o pago por Yape esperando revisión (hasta 24 h)
HORAS_SIN_RESPUESTA = 48  # pedido sin ningún taller después de 48 h: se libera gratis (que el cliente reciba respuesta)
# Modo lanzamiento (Percy 27-11-2026, «okey está bien»): que los talleres nuevos vean clientes antes de chocar con el cupo.
# Hasta esta fecha (incluida) la cuenta sin plan tiene PEDIDOS_GRATIS_LANZAMIENTO por semana. None = apagado.
LANZAMIENTO_HASTA = date(2026, 12, 27)
PEDIDOS_GRATIS_LANZAMIENTO = 3


def en_lanzamiento() -> bool:
    return bool(LANZAMIENTO_HASTA) and timezone.localdate() <= LANZAMIENTO_HASTA


def pedidos_gratis_semana() -> int:
    return PEDIDOS_GRATIS_LANZAMIENTO if en_lanzamiento() else PEDIDOS_GRATIS_SEMANA


class Medios(float):
    """Cupo con medios clientes: se ve «1½» o «½» (Percy 14-12-2026: WhatsApp 1, Messenger o comentario ½)."""
    def __str__(self):
        ent, medio = int(self), (self % 1) >= 0.5
        return f"{ent or ''}½" if medio else str(ent)


def _cupo_texto(medios: int):
    """2 medios = 1 cliente. Enteros siguen siendo int (el resto del código y los tests no cambian)."""
    return medios // 2 if medios % 2 == 0 else Medios(medios / 2)


@dataclass
class AccesoPedidos:
    puede: bool
    motivo: str = ""  # «cuenta» | «rol» | «ficha» | «cupo» | ""
    restantes: int | None = None  # None = sin tope semanal (Ilimitado pagado)
    tope: int | None = None
    vuelve: object = None  # cuándo se libera el próximo cupo (si se acabó)
    beneficio: bool = False  # el permiso viene de una oferta, no del cupo semanal
    lanzamiento: object = None  # fecha fin del regalo de lanzamiento si el tope gratis viene de ahí
    medios: int | None = None  # lo que le queda en medios clientes (2 = un cliente con WhatsApp); None = sin tope

    @property
    def queda_txt(self) -> str:
        """«Te queda ½ cliente» / «Te queda 1 cliente» / «Te quedan 1½ clientes» (½ y 1 van en singular)."""
        n = self.restantes
        if not n:
            return ""
        medios = self.medios if self.medios is not None else int(n) * 2  # oferta: cuenta clientes enteros
        return f"Te queda {n} cliente" if medios <= 2 else f"Te quedan {n} clientes"


def _cuentas_del_dispositivo(request, usuario) -> list[int]:
    """Esta cuenta y las otras usadas en este navegador: el cupo semanal se cuenta junto (sin SMS, freno parcial)."""
    if request is None:
        return [usuario.pk]
    from cuentas.dispositivo import cuentas_recordadas
    return list({usuario.pk, *cuentas_recordadas(request)})


def ficha_para_pedidos(usuario):
    """Ficha propia y completa de taller o servicio: el rol solo no basta (se elige con un clic)."""
    perfil = usuario.perfiles.filter(activo=True, tipo__in=ROLES_PEDIDOS).first()
    return perfil if ficha_completa(perfil) else None


def acceso_pedidos(usuario, request=None) -> AccesoPedidos:
    """¿Puede abrir el WhatsApp o la publicación de un cliente NUEVO que busca taller?"""
    if not usuario.is_authenticated:
        return AccesoPedidos(False, "cuenta")
    if sin_limite(usuario) or usuario.is_staff:
        return AccesoPedidos(True)
    if getattr(usuario, "rol", "") not in ROLES_PEDIDOS:
        return AccesoPedidos(False, "rol")
    if not ficha_para_pedidos(usuario):
        return AccesoPedidos(False, "ficha")
    vigentes = list(suscripciones_vigentes(usuario))
    if any(s.avisos_restantes is None and not s.es_prueba for s in vigentes):  # Ilimitado pagado
        return AccesoPedidos(True)
    oferta = Beneficio.disponibles(usuario, Beneficio.Tipo.CONTACTOS)
    if oferta:
        return AccesoPedidos(True, "", oferta, None, None, True)
    from .models import Pago, PedidoContacto
    pago_en_revision = Pago.objects.filter(usuario=usuario, estado=Pago.Estado.PENDIENTE,
                                           creado__gte=timezone.now() - timedelta(hours=24)
                                           ).exclude(plan__avisos=0).exists()  # la alerta de S/ 5 no da clientes
    con_plan = bool(vigentes or pago_en_revision)
    tope = PEDIDOS_SEMANA_PAQUETE if con_plan else pedidos_gratis_semana()
    lanzamiento = LANZAMIENTO_HASTA if (not con_plan and en_lanzamiento()) else None
    desde = timezone.now() - timedelta(days=7)
    usados = list(PedidoContacto.objects.filter(usuario_id__in=_cuentas_del_dispositivo(request, usuario), creado__gte=desde,
                                                 gratis_sin_respuesta=False, beneficio__isnull=True)
                  .order_by("creado").values_list("creado", "peso"))
    tope_m = tope * 2  # en medios: WhatsApp gasta 2, Messenger o comentario 1 (Percy 14-12-2026)
    gastado = sum(peso for _, peso in usados)
    medios = max(0, tope_m - gastado)
    vuelve = None
    if medios < 1:  # cuándo se libera el primer medio: cuando vence lo bastante de lo más antiguo
        libre = 0
        for creado, peso in usados:
            libre += peso
            if tope_m - (gastado - libre) >= 1:
                vuelve = creado + timedelta(days=7)
                break
    return AccesoPedidos(medios >= 1, "" if medios >= 1 else "cupo", _cupo_texto(medios), tope, vuelve, False, lanzamiento,
                         medios)


def pedido_sin_respuesta(pedido) -> bool:
    """Nadie le escribió en HORAS_SIN_RESPUESTA: cualquier taller con ficha completa le escribe gratis."""
    return (pedido.publicado <= timezone.now() - timedelta(hours=HORAS_SIN_RESPUESTA)
            and not pedido.contactos.exists())


def puede_reactivar(usuario, aviso) -> Cupo:
    """Reactivar un aviso pausado no puede saltarse el cupo gratis (pausar A, publicar B y reactivar A)."""
    if sin_limite(usuario) or aviso.suscripcion_id or aviso.beneficio_id or not aviso.autor_id:
        return Cupo(True)
    gratis = plan_gratis()
    limite = (gratis.avisos or 1) if gratis else 1
    # mismo conteo que cupo(): los avisos de ofertas no gastan el gratis y el que espera la confirmación sí
    activos = (Aviso.vigentes().filter(autor=usuario, suscripcion__isnull=True, beneficio__isnull=True).exclude(pk=aviso.pk).count()
               + Aviso.objects.filter(autor=usuario, suscripcion__isnull=True, beneficio__isnull=True,
                                      estado=Aviso.Estado.ESPERA).exclude(pk=aviso.pk).count())
    if activos < limite or suscripciones_vigentes(usuario).exists():  # con plan, cupo() también lo dejaría publicar
        return Cupo(True)
    return Cupo(False, None, "Ya tienes otro aviso gratis visible. Pausa ese para mostrar este, o elige un plan para tener los dos visibles.")


def prueba_usada_en_dispositivo(request, usuario) -> bool:
    """Antiabuso de la prueba gratis: sin SMS, una cuenta nueva con otro celular no trae otra prueba si en este
    navegador ya se usó una (cookie firmada de cuentas/dispositivo.py)."""
    if request is None:
        return False
    from cuentas.dispositivo import cuentas_recordadas
    otras = [i for i in cuentas_recordadas(request) if i != usuario.pk]
    if not otras:
        return False
    from directorio.models import Perfil
    return (Suscripcion.objects.filter(usuario_id__in=otras, es_prueba=True).exists()
            or Perfil.objects.filter(dueno_id__in=otras, prueba_usada__isnull=False).exists())


def publicar_en_espera(usuario) -> int:
    """Al confirmar el celular, el aviso que dejó escrito en el alta sale publicado desde ahora (Claude 27-11-2026).
    Si tiene más de 7 días queda pausado (un pedido viejo ya no sirve: lo reactiva si quiere). El update condicionado
    a estado=espera evita publicarlo dos veces si dos guardados llegan juntos."""
    ahora, n = timezone.now(), 0
    for aviso in Aviso.objects.filter(autor=usuario, estado=Aviso.Estado.ESPERA):
        if aviso.creado < ahora - timedelta(days=7):
            Aviso.objects.filter(pk=aviso.pk, estado=Aviso.Estado.ESPERA).update(estado=Aviso.Estado.PAUSADO)
            continue
        dias = max(1, (aviso.vence - aviso.creado).days) if aviso.vence and aviso.creado else 15
        vence = ahora + timedelta(days=dias)
        publicado = Aviso.objects.filter(pk=aviso.pk, estado=Aviso.Estado.ESPERA).update(
            estado=Aviso.Estado.ACTIVO, creado=ahora, vence=vence)
        if publicado:
            n += 1
            aviso.estado, aviso.creado, aviso.vence = Aviso.Estado.ACTIVO, ahora, vence
            _anunciar_en_grupo(aviso)
    return n
