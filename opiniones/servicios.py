from datetime import timedelta

from django.utils import timezone

from .models import Opinion

DIAS_DESDE_REGISTRO = 7  # a los 2 días casi nadie cerró un trato (council 14-12-2026)
DIAS_ENTRE_PREGUNTAS = 30
# Páginas donde puede salir la tarjeta (no en formularios, chat ni cuenta)
# Claude 09-12-2026 (council UX): solo en Para ti; en Mensajes, Mi ficha y listas tapaba la primera vista
PAGINAS = {"para_ti"}  # en Inicio competía con la guía de inicio y el buscador (council UX)

PREGUNTAS = {
    "taller": "¿ya te escribió algún cliente o maquinista por ChambaTex?",
    "proveedor": "¿ya te escribió algún cliente por ChambaTex?",
    "maquinista": "¿ya encontraste chamba con ChambaTex?",
    "tienda": "¿ya te escribió algún comprador por ChambaTex?",
    "marca": "¿ya encontraste taller para tu pedido?",
    "cliente": "¿ya encontraste taller para tu pedido?",
    "particular": "¿ya encontraste lo que buscabas?",
}


def primer_nombre(usuario) -> str:
    nombre = (usuario.nombre or "").strip()
    if not nombre or nombre.startswith("Usuario "):
        return ""
    primero = nombre.split()[0].capitalize()
    # nombres genéricos («Taller Luz», «Cliente») no se usan como saludo
    return "" if primero.lower() in {"taller", "cliente", "maquinista", "proveedor", "tienda", "marca", "confecciones"} else primero


def pregunta_para(usuario) -> str:
    return PREGUNTAS.get(usuario.rol, "¿te está sirviendo ChambaTex?")


def toca_preguntar(request) -> bool:
    """Una consulta como máximo por sesión y día (se guarda en la sesión)."""
    u = request.user
    if not u.is_authenticated or u.is_staff:
        return False
    hoy = timezone.localdate().isoformat()
    marca = request.session.get("opinion_visto")
    if marca and marca.get("dia") == hoy:
        return bool(marca.get("toca"))
    ahora = timezone.now()
    toca = bool(u.creado and u.creado <= ahora - timedelta(days=DIAS_DESDE_REGISTRO)) and not Opinion.objects.filter(
        usuario=u, creado__gte=ahora - timedelta(days=DIAS_ENTRE_PREGUNTAS)).exists()
    request.session["opinion_visto"] = {"dia": hoy, "toca": toca}
    return toca


def ya_respondio(request):
    request.session["opinion_visto"] = {"dia": timezone.localdate().isoformat(), "toca": False}


def avisar(op: Opinion):
    from django.db import transaction

    from sitio.notificaciones import avisar_telegram, enlace_admin
    if op.respuesta == Opinion.Respuesta.CERRADO:
        return
    nombre = op.usuario.nombre or "Sin nombre"
    texto = (f"💬 Opinión de un usuario de ChambaTex\n{nombre} · {op.usuario.get_rol_display()}\n"
             f"«{op.pregunta}» → {op.get_respuesta_display()}"
             + (f"\nComentario: {op.comentario}" if op.comentario else "")
             + f"\nVer: {enlace_admin('opiniones', 'opinion', op.pk)}")
    transaction.on_commit(lambda: avisar_telegram(texto))
