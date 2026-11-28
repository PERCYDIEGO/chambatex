from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import Beneficio, Invitacion

BIENVENIDA = {
    "taller": (("contactos", 5, 7), ("destacado", 7, 7)),
    "proveedor": (("contactos", 5, 7), ("destacado", 7, 7)),
    "tienda": (("contactos", 5, 7), ("destacado", 7, 7)),
    "maquinista": (("postulaciones", 5, 7), ("destacado", 7, 7)),
    "cliente": (("destacado", 7, 7),),
    "marca": (("destacado", 7, 7),),
    "particular": (("destacado", 7, 7),),
}
ROLES_CONTACTOS = ("taller", "proveedor", "tienda")


def texto_bienvenida(rol):
    """Lo que recibe al confirmar su celular, dicho igual en el alta, en «Confirma tu celular» y en Mis ofertas."""
    if rol in ROLES_CONTACTOS:
        return "5 clientes para escribirles gratis y tu ficha destacada 7 días"
    if rol == "maquinista":
        return "5 postulaciones destacadas (sales primero ante el taller) y tu ficha destacada 7 días"
    if rol in BIENVENIDA:
        return "tus avisos destacados 7 días (salen primero)"
    return "un regalo de bienvenida según lo que haces"


def premio_referido(rol):
    if rol in ROLES_CONTACTOS:
        return "3 clientes más"
    if rol == "maquinista":
        return "3 postulaciones destacadas más"
    return "3 días más con tus avisos destacados"


def destacar(usuario, dias, origen=Beneficio.Origen.BIENVENIDA, invitador=None):
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return
    from avisos.models import Aviso
    from directorio.models import Perfil

    hasta = timezone.now() + timedelta(days=dias)
    Beneficio.otorgar(usuario, Beneficio.Tipo.DESTACADO, dias, dias, origen, invitador)
    Perfil.objects.filter(dueno=usuario, activo=True).filter(
        Q(destacado_hasta__isnull=True) | Q(destacado_hasta__lt=hasta)).update(destacado_hasta=hasta)
    Aviso.objects.filter(autor=usuario, estado=Aviso.Estado.ACTIVO).filter(
        Q(destacado_hasta__isnull=True) | Q(destacado_hasta__lt=hasta)).update(destacado_hasta=hasta)


def otorgar_bienvenida(usuario):
    if not usuario or not getattr(usuario, "is_authenticated", False) or usuario.is_staff or usuario.is_superuser:
        return False
    if not getattr(usuario, "ofertas_pendientes", False):
        return False
    if Beneficio.objects.filter(usuario=usuario, origen=Beneficio.Origen.BIENVENIDA).exists():
        return False
    reglas = BIENVENIDA.get(getattr(usuario, "rol", ""), ())
    if not reglas:
        return False
    for tipo, cantidad, dias in reglas:
        if tipo == Beneficio.Tipo.DESTACADO:
            destacar(usuario, dias)
        else:
            Beneficio.otorgar(usuario, tipo, cantidad, dias, Beneficio.Origen.BIENVENIDA)
    usuario.__class__.objects.filter(pk=usuario.pk).update(ofertas_pendientes=False)
    return True


def otorgar_referido(invitado):
    if not invitado or not getattr(invitado, "is_authenticated", False) or invitado.is_staff or invitado.is_superuser:
        return
    invitador_id = getattr(invitado, "invitado_por_id", None)
    if not invitador_id:
        return
    from cuentas.models import Usuario

    invitador = Usuario.objects.filter(pk=invitador_id).first()
    if invitador is None or invitador.pk == invitado.pk:
        return
    # Claude 27-11-2026: el enlace de invitación ya no se «gasta» (antes moría con el primer invitado confirmado).
    # Solo se anota el último uso. El premio es el que le sirve a cada uno (mismo texto en premio_referido()).
    Invitacion.objects.filter(invitador=invitador).update(usado_por=invitado, usado_en=timezone.now())
    rol = getattr(invitador, "rol", "")
    if rol in ROLES_CONTACTOS:
        Beneficio.otorgar(invitador, Beneficio.Tipo.CONTACTOS, 3, 30, Beneficio.Origen.REFERIDO, invitado)
    elif rol == "maquinista":
        Beneficio.otorgar(invitador, Beneficio.Tipo.POSTULACIONES, 3, 30, Beneficio.Origen.REFERIDO, invitado)
    elif not Beneficio.objects.filter(usuario=invitador, tipo=Beneficio.Tipo.DESTACADO, origen=Beneficio.Origen.REFERIDO,
                                      invitador=invitado).exists():
        destacar(invitador, 3, Beneficio.Origen.REFERIDO, invitado)  # cliente, marca o particular: avisos destacados
    if (Usuario.objects.filter(invitado_por=invitador, celular_verificado=True).count() >= 3
            and Beneficio.otorgar(invitador, Beneficio.Tipo.AVISOS, 10, 30, Beneficio.Origen.REFERIDO)):
        destacar(invitador, 7, Beneficio.Origen.REFERIDO)  # solo la primera vez que llega a 3 confirmados


def otorgar_por_verificacion(usuario):
    if not usuario or not getattr(usuario, "celular_verificado", False):
        return
    if getattr(usuario, "ofertas_pendientes", False):
        otorgar_bienvenida(usuario)
    otorgar_referido(usuario)
