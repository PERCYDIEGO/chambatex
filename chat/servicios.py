from datetime import datetime, timezone as dt_timezone

from django.db import transaction
from django.db.models import Count, Exists, F, Max, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from avisos.buscador import plano
from avisos.models import Aviso
from comunidad.models import Post
from cuentas.models import Usuario, normalizar_celular

from .models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta

DESDE_SIEMPRE = Value(datetime(2000, 1, 1, tzinfo=dt_timezone.utc))


TIPOS_CITABLES = (Mensaje.Tipo.TEXTO, Mensaje.Tipo.PROPUESTA)


def conversaciones_de(usuario):
    mio = Participante.objects.filter(conversacion=OuterRef("pk"), usuario=usuario)
    return (Conversacion.objects.filter(participantes__usuario=usuario, activa=True, tipo=Conversacion.Tipo.DIRECTA)
            .annotate(eliminado_hasta=Subquery(mio.values("eliminado_hasta")[:1]),
                      ult_msg=Max("mensajes__creado", filter=Q(mensajes__oculto=False)), n_msgs=Count("mensajes", filter=Q(mensajes__oculto=False), distinct=True))
            .filter(Q(n_msgs__gt=0) | Q(creado_por=usuario))  # abrir el chat sin escribir no le aparece al otro
            .filter(Q(eliminado_hasta__isnull=True) | Q(ult_msg__gt=F("eliminado_hasta")))  # eliminado: vuelve si hay algo nuevo
            .prefetch_related("participantes__usuario", "aviso", "perfil")
            .order_by(F("ult_msg").desc(nulls_last=True), "-actualizado"))  # Postgres pone los nulos primero


def buscar_conversaciones(conversaciones, consulta):
    faltan = {c.pk: c for c in conversaciones if consulta not in plano(c.nombre_ui)}
    mensajes = (Mensaje.objects.filter(conversacion_id__in=faltan, oculto=False).exclude(texto="")
                .select_related("propuesta").order_by("-creado", "-id"))
    for mensaje in mensajes.iterator():
        hasta = faltan[mensaje.conversacion_id].eliminado_hasta if mensaje.conversacion_id in faltan else None
        if hasta and mensaje.creado <= hasta:
            continue
        if mensaje.conversacion_id in faltan and consulta in plano(mensaje.texto):
            conversacion = faltan.pop(mensaje.conversacion_id)
            conversacion.ultimo = mensaje
            if not faltan:
                break
    return [c for c in conversaciones if c.pk not in faltan]


@transaction.atomic
def obtener_o_crear_directa(usuario, otro, aviso=None, perfil=None, antes_de_crear=None):
    """`antes_de_crear`: función que devuelve un texto de error para no abrir una conversación NUEVA (el freno
    diario de contactos); seguir una conversación que ya existe nunca se frena."""
    bloqueado = Bloqueo.objects.filter(
        Q(bloqueador=usuario, bloqueado=otro) | Q(bloqueador=otro, bloqueado=usuario)
    ).exists()
    if bloqueado:
        return None, False, "No se puede iniciar chat con este usuario."
    # Dos toques a la vez no crean dos conversaciones; en orden de pk para que dos personas no se traben entre sí.
    list(Usuario.objects.select_for_update(no_key=True).filter(pk__in=[usuario.pk, otro.pk]).order_by("pk").values_list("pk"))
    # Directa = exactamente estos 2. Se filtra por subconsultas para que los JOIN no inflen el conteo.
    de_usuario = Participante.objects.filter(usuario=usuario).values("conversacion_id")
    de_otro = Participante.objects.filter(usuario=otro).values("conversacion_id")
    qs = (Conversacion.objects.filter(tipo=Conversacion.Tipo.DIRECTA, activa=True, id__in=de_usuario)
          .filter(id__in=de_otro, aviso=aviso, perfil=perfil))
    conv = qs.annotate(n=Count("participantes", distinct=True)).filter(n=2).order_by("id").first()
    if conv:
        return conv, False, None
    if antes_de_crear:
        error = antes_de_crear()
        if error:
            return None, False, error
    conv = Conversacion.objects.create(tipo=Conversacion.Tipo.DIRECTA, aviso=aviso, perfil=perfil, creado_por=usuario)
    Participante.objects.bulk_create([Participante(conversacion=conv, usuario=usuario), Participante(conversacion=conv, usuario=otro)])
    return conv, True, None


def hay_bloqueo(conv, usuario):
    """Bloqueo en cualquier sentido entre el usuario y los demás participantes."""
    otros = conv.participantes.exclude(usuario=usuario).values("usuario")
    return Bloqueo.objects.filter(Q(bloqueador=usuario, bloqueado__in=otros) | Q(bloqueador__in=otros, bloqueado=usuario)).exists()


def marcar_leido(conv, usuario, hasta):
    """`hasta`: fecha del último mensaje que se mostró (no «ahora»: uno que llegó mientras se armaba la página no se vio)."""
    if hasta:
        (Participante.objects.filter(conversacion=conv, usuario=usuario)
         .filter(Q(ultimo_leido__isnull=True) | Q(ultimo_leido__lt=hasta)).update(ultimo_leido=hasta))


def eliminar_para(conv, usuario, visto=None):
    """Vacía el chat solo para `usuario`, como WhatsApp. Corta en `visto`, el último mensaje en pantalla al abrir la
    confirmación (sin él, en lo último que leyó o escribió): lo que llegó mientras confirmaba no se pierde."""
    mio = Participante.objects.get(conversacion=conv, usuario=usuario)
    propio = conv.mensajes.filter(autor=usuario).aggregate(m=Max("creado"))["m"]
    hasta = max(filter(None, (mio.ultimo_leido, propio)), default=conv.creado)
    if visto:
        hasta = conv.mensajes.filter(pk__lte=visto).aggregate(m=Max("creado"))["m"] or hasta
    Participante.objects.filter(pk=mio.pk).update(eliminado_hasta=hasta, ultimo_leido=hasta)


def _nombre_sin_celular(valor):
    nombre = (valor or "").strip()
    digitos = normalizar_celular(nombre)
    return "" if len(digitos) == 9 and digitos.startswith("9") else nombre


def nombre_de(usuario) -> str:
    """Nombre de la ficha para negocios y primer nombre para personas."""
    if usuario is None:
        return "Cuenta eliminada"
    nombre = _nombre_sin_celular(usuario.nombre)
    if nombre.startswith("Usuario "):
        nombre = ""
    negocio = usuario.rol in (Usuario.Rol.TALLER, Usuario.Rol.PROVEEDOR, Usuario.Rol.TIENDA)
    if negocio or not nombre:
        perfiles = getattr(usuario, "perfiles_chat", None)
        ficha = next(iter(perfiles), None) if perfiles is not None else (
            usuario.perfiles.filter(activo=True).only("nombre").order_by("pk").first() if usuario.pk else None
        )
        nombre_ficha = _nombre_sin_celular(ficha.nombre) if ficha else ""
        if nombre_ficha:
            return nombre_ficha if negocio else nombre_ficha.split()[0]
    if nombre:
        return nombre.split()[0]
    return usuario.get_rol_display() if getattr(usuario, "rol", "") else "Usuario"


def sin_leer_total(usuario) -> int:
    """Conversaciones con mensajes de otros que el usuario aún no vio (para el contador de «Mensajes»)."""
    if not getattr(usuario, "is_authenticated", False):
        return 0
    nuevos = (Mensaje.objects.filter(conversacion=OuterRef("conversacion_id"), oculto=False)
              .exclude(autor=usuario)
              .filter(creado__gt=Coalesce(OuterRef("ultimo_leido"), DESDE_SIEMPRE)))
    directas = Participante.objects.filter(
        usuario=usuario, conversacion__activa=True, conversacion__tipo=Conversacion.Tipo.DIRECTA,
    ).filter(Exists(nuevos)).count()
    return directas + int(nuevos_del_grupo(usuario).exists())


def mensajes_visibles_grupo(mensajes, usuario):
    visibles = mensajes.filter(oculto=False).exclude(
        Q(aviso__estado=Aviso.Estado.OCULTO) | Q(post__estado=Post.Estado.OCULTO)
        | Q(respuesta__estado=Post.Estado.OCULTO) | Q(respuesta__post__estado=Post.Estado.OCULTO),
    )
    if getattr(usuario, "is_authenticated", False):
        bloqueados = Bloqueo.objects.filter(bloqueador=usuario).values("bloqueado_id")
        identificados = Q(post__isnull=True) | Q(post__anonimo=False)
        visibles = visibles.exclude(identificados & Q(autor_id__in=bloqueados))
    return visibles


def nuevos_del_grupo(usuario, *, conversacion=None, solo_respuestas=False, desde=None):
    grupos = Conversacion.objects.filter(tipo=Conversacion.Tipo.GRUPO, activa=True).order_by("pk")
    grupo_id = conversacion.pk if conversacion else grupos.values("pk")[:1]
    participacion = Participante.objects.filter(
        conversacion_id=OuterRef("conversacion_id"), usuario=usuario, expulsado=False,
    )
    mensajes = Mensaje.objects.filter(conversacion_id=grupo_id).exclude(autor=usuario)
    if desde is not None:
        mensajes = mensajes.filter(creado__gt=desde)
    if solo_respuestas:
        mensajes = mensajes.filter(responde_a__autor=usuario)
    nuevos = participacion.filter(Q(ultimo_leido__lt=OuterRef("creado")) | (
        Q(ultimo_leido__isnull=True) & Q(creado__lt=OuterRef("creado"))
    )).filter(Q(silenciado=False) | Q(usuario_id=OuterRef("responde_a__autor_id")))
    visibles = mensajes_visibles_grupo(mensajes, usuario)
    return visibles.filter(Exists(nuevos))


def _sistema(conv, texto, propuesta=None, autor=None):
    m = Mensaje.objects.create(conversacion=conv, autor=autor, tipo=Mensaje.Tipo.SISTEMA, texto=texto, propuesta=propuesta)
    conv.save(update_fields=["actualizado"])
    return m


@transaction.atomic
def proponer(conv, usuario, **datos) -> Propuesta:
    """Nueva propuesta: la que seguía pendiente en esta conversación queda «Reemplazada» (y su tarjeta se actualiza)."""
    Conversacion.objects.select_for_update().filter(pk=conv.pk).first()  # dos envíos a la vez no dejan dos pendientes
    for vieja in conv.propuestas.filter(estado=Propuesta.Estado.PENDIENTE):
        vieja.estado, vieja.respondida = Propuesta.Estado.RETIRADA, timezone.now()
        vieja.save(update_fields=["estado", "respondida"])
        _sistema(conv, f"{nombre_de(usuario)} envió una nueva propuesta; la anterior quedó reemplazada.", propuesta=vieja, autor=usuario)
    if datos.get("total") is None and datos.get("cantidad") and datos.get("precio_unitario") is not None:
        datos["total"] = datos["cantidad"] * datos["precio_unitario"]
    prop = Propuesta.objects.create(conversacion=conv, autor=usuario, **datos)
    Mensaje.objects.create(conversacion=conv, autor=usuario, tipo=Mensaje.Tipo.PROPUESTA, propuesta=prop)
    conv.save(update_fields=["actualizado"])
    _avisar_verificacion(conv)
    return prop


def _avisar_verificacion(conv):
    """Percy 03-12-2026: la verificación es el paso previo al trato. Con la 1.ª propuesta se avisa (una vez) quién falta."""
    from directorio.verificacion import pendientes_para_trato
    pend = [p for p in pendientes_para_trato(conv) if p["estado"] != "revision"]
    if not pend or conv.mensajes.filter(tipo=Mensaje.Tipo.SISTEMA, texto__startswith="Para cerrar el trato").exists():
        return
    nombres = " y ".join(p["nombre"] for p in pend)
    _sistema(conv, f"Para cerrar el trato, {nombres} debe{'n' if len(pend) > 1 else ''} verificarse primero "
                   "(recibo, local y fotos; una sola vez, en «Mi ficha → Verificar»). Mientras, pueden seguir conversando.")


RESPUESTAS = {
    "aceptar": (Propuesta.Estado.ACEPTADA, "{n} aceptó la propuesta. ¡Trato cerrado! Queda en «Mis tratos»."),
    "cambio": (Propuesta.Estado.CAMBIO, "{n} pidió cambios a la propuesta."),
    "rechazar": (Propuesta.Estado.RECHAZADA, "{n} no aceptó la propuesta."),
}


@transaction.atomic
def responder(prop: Propuesta, usuario, accion: str, motivo: str = "") -> str | None:
    """Solo responde la otra persona y solo si sigue pendiente. Devuelve un error o None."""
    if accion not in RESPUESTAS:
        return "Respuesta no válida."
    # Mismo candado y mismo orden que proponer(): si no, una propuesta nueva podía pisar la recién aceptada.
    Conversacion.objects.select_for_update().filter(pk=prop.conversacion_id).first()
    prop = Propuesta.objects.select_for_update().get(pk=prop.pk)
    if prop.autor_id == usuario.id:
        return "No puedes responder tu propia propuesta."
    if prop.estado != Propuesta.Estado.PENDIENTE:
        return "Esta propuesta ya fue respondida o reemplazada."
    if prop.autor_id is None:
        return "Esa persona eliminó su cuenta: ya no se puede responder su propuesta."
    if accion == "aceptar":  # Percy 03-12-2026: la verificación es el paso previo a cerrar el trato
        from directorio.verificacion import error_para_trato
        error = error_para_trato(prop.conversacion, usuario)
        if error:
            return error
    estado, texto = RESPUESTAS[accion]
    prop.estado, prop.respondida_por, prop.respondida = estado, usuario, timezone.now()
    prop.save(update_fields=["estado", "respondida_por", "respondida"])
    texto = texto.format(n=nombre_de(usuario))
    if motivo:
        texto += f" Motivo: {motivo[:200]}"
    _sistema(prop.conversacion, texto, propuesta=prop, autor=usuario)
    if estado == Propuesta.Estado.ACEPTADA:
        from resenas.servicios import programar_recordatorio
        programar_recordatorio(prop)  # el cliente califica el día después de la entrega (máx. 2 avisos)
    return None


def compartir_whatsapp(conv, usuario) -> bool:
    """Marca que el usuario acepta mostrar su WhatsApp. Devuelve True si ya aceptaron los dos."""
    hecho = Participante.objects.filter(conversacion=conv, usuario=usuario, comparte_whatsapp=False).update(comparte_whatsapp=True)
    ambos = not conv.participantes.filter(comparte_whatsapp=False).exists()
    if hecho:
        _sistema(conv, f"{nombre_de(usuario)} quiere seguir por WhatsApp."
                       + (" Ya pueden abrirlo los dos." if ambos else " Se abre cuando la otra persona también acepte."), autor=usuario)
    return ambos


def hubo_trato(usuario, otro) -> bool:
    """¿Cerraron al menos un trato (propuesta aceptada) entre estos dos usuarios?"""
    if not usuario or not otro or usuario.pk == otro.pk:
        return False
    return (Propuesta.objects.filter(estado=Propuesta.Estado.ACEPTADA, conversacion__participantes__usuario=usuario,
                                    conversacion__tipo=Conversacion.Tipo.DIRECTA)
            .filter(conversacion__participantes__usuario=otro).exists())


def perfil_a_resenar(prop, usuario=None):
    """Ficha de la contraparte de quien aceptó; nunca la ficha del propio dueño."""
    from directorio.models import Perfil

    usuario = usuario or prop.respondida_por
    if not usuario or not prop.autor_id or prop.autor_id == usuario.id:
        return None
    perfil = prop.conversacion.perfil
    if perfil and perfil.dueno_id and perfil.dueno_id != usuario.id:
        return perfil
    otro = next((p.usuario_id for p in prop.conversacion.participantes.all() if p.usuario_id != usuario.id), None)
    return Perfil.objects.filter(dueno_id=otro, activo=True).order_by("pk").first() if otro else None


def tratos_de(usuario):
    return (Propuesta.objects.filter(estado=Propuesta.Estado.ACEPTADA, conversacion__participantes__usuario=usuario)
            .select_related("conversacion__perfil", "conversacion__aviso", "autor", "respondida_por")
            .prefetch_related("conversacion__participantes__usuario").distinct().order_by("-respondida", "-id"))


def preguntas_rapidas(conv, usuario) -> list[str]:
    """Frases para empezar según de qué trata el chat y quién escribe (se pegan en el campo, no se envían solas)."""
    aviso, perfil = conv.aviso, conv.perfil
    es_dueno_aviso = bool(aviso and aviso.autor_id == usuario.id)
    es_dueno_ficha = bool(perfil and perfil.dueno_id == usuario.id)
    if aviso and aviso.tipo == "taller":
        if es_dueno_aviso:
            return ["¿Cuánto me cobrarías por prenda?", "¿Para qué fecha podrías entregar?", "¿Tienes fotos de trabajos parecidos?"]
        return ["Hola, puedo hacer tu pedido. ¿Qué prenda y cuántas son?", "¿Para qué fecha lo necesitas?",
                "¿Tienes muestra o ficha técnica?", "¿La tela la pones tú o la consigo yo?"]
    if aviso and aviso.tipo == "personal":
        if es_dueno_aviso:
            return ["¿Qué máquinas manejas?", "¿Cuándo podrías empezar?", "¿Tienes experiencia en esta prenda?"]
        return ["Hola, me interesa el puesto. ¿Cuánto es el pago?", "¿Cuál es el horario?", "¿Dónde queda el taller?",
                "¿Es por destajo o sueldo fijo?"]
    if aviso and aviso.tipo in ("servicio", "trabajo"):
        return ["Hola, ¿sigues disponible?", "¿Cuánto cobras?", "¿Cuándo podrías empezar?"]
    if perfil and not es_dueno_ficha:
        if perfil.tipo == "tienda":
            return ["Hola, ¿sigue disponible?", "¿Cuál es el precio final?", "¿Hacen envío o entrega en Gamarra?"]
        if perfil.tipo == "maquinista":
            return ["Hola, tengo trabajo para ti. ¿Estás disponible?", "¿Qué máquinas manejas?", "¿Cuánto cobras por día o por prenda?"]
        if perfil.tipo == "proveedor":
            return ["Hola, ¿cuánto cobras por este servicio?", "¿Cuál es tu pedido mínimo?", "¿En cuántos días entregas?"]
        return ["Hola, quiero cotizar un pedido. ¿Qué prendas trabajas?", "¿Cuál es tu pedido mínimo?",
                "¿En cuánto tiempo entregas?", "¿Puedo ver fotos de tus trabajos?"]
    return ["Hola, ¿cómo estás?", "¿Podemos coordinar los detalles?"]
