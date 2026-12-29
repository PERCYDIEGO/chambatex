"""Vistas y puentes del grupo de ChambaTex."""
import logging
from datetime import timedelta
from functools import wraps
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.db import transaction
from django.db.models import F, Prefetch, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from avisos import servicios as servicios_avisos
from avisos.models import Aviso
from comunidad.models import Post, Respuesta
from cuentas.verificacion import celular_verificado
from directorio.models import Perfil
from sitio.notificaciones import avisar_telegram, enlace_admin, url_absoluta

from . import moderador, servicios
from .models import Conversacion, Mensaje, Participante, Reporte


log = logging.getLogger(__name__)
SALT_INVITACION = "chat.grupo.invitacion"
BORRADOR = "grupo_borrador"
LIMA = ZoneInfo("America/Lima")


def _grupos():
    return Conversacion.objects.filter(tipo=Conversacion.Tipo.GRUPO, activa=True).order_by("pk")


def el_grupo():
    conv = _grupos().first()
    if conv is None:
        raise Http404()
    return conv


def _noindex(vista):
    @wraps(vista)
    def con_cabecera(request, *args, **kwargs):
        try:
            respuesta = vista(request, *args, **kwargs)
        except Http404:
            from django.views.defaults import page_not_found
            respuesta = page_not_found(request, Http404())
        respuesta["X-Robots-Tag"] = "noindex"
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta
    return con_cabecera


def enlace_invitacion(conv):
    token = signing.dumps(conv.pk, salt=SALT_INVITACION)
    return url_absoluta(reverse("chat:grupo_invitacion", args=[token]))


@_noindex
@require_safe
@login_required
def invitacion(request, token):
    conv = el_grupo()
    try:
        pk = signing.loads(token, salt=SALT_INVITACION, max_age=timedelta(days=30))
    except signing.BadSignature as error:
        raise Http404() from error
    if pk != conv.pk:
        raise Http404()
    Participante.objects.get_or_create(conversacion=conv, usuario=request.user, defaults={"silenciado": True})
    return redirect("chat:grupo")


def _participante(conv, usuario):
    if usuario.is_authenticated:
        return conv.participantes.filter(usuario=usuario).first()
    return None


def _acceso(conv, usuario, participante):
    return usuario.is_authenticated and (
        conv.publico or usuario.is_staff or bool(participante and not participante.expulsado)
    )


def grupo_disponible(usuario):
    conv = _grupos().first()
    # Abierto, el botón también sale sin cuenta: lleva a entrar.
    return conv is not None and (conv.publico or _acceso(conv, usuario, _participante(conv, usuario)))


def _visibles(conv, usuario):
    return servicios.mensajes_visibles_grupo(conv.mensajes.all(), usuario)


def _autor(mensaje):
    if mensaje.post_id and mensaje.post.anonimo:
        return "Anónimo"
    if not mensaje.autor_id and mensaje.tipo == Mensaje.Tipo.SISTEMA:
        return "ChambaTex"
    return servicios.nombre_de(mensaje.autor)


def _texto_visible(mensaje):
    return moderador.limpiar(mensaje.texto)[0] if mensaje.aviso_id else mensaje.texto


def _presentar(visibles, mensajes):
    citas = {m.responde_a_id for m in mensajes if m.responde_a_id}
    citas_visibles = set(visibles.filter(pk__in=citas).values_list("pk", flat=True)) if citas else set()
    for m in mensajes:
        m.nombre_grupo = _autor(m)
        m.nombre_citado = _autor(m.responde_a) if m.responde_a_id in citas_visibles else ""
        m.anonimo_grupo = bool(m.post_id and m.post.anonimo)
        m.ficha_grupo = next(iter(m.autor.perfiles_chat), None) if m.autor_id and not m.anonimo_grupo else None
        m.texto = _texto_visible(m)
        m.texto_citado = _texto_visible(m.responde_a) if m.nombre_citado else ""
        if m.aviso_id:
            m.pago_grupo = moderador.limpiar(m.aviso.pago)[0]


def _pregunta_del_dia(conv):
    ahora = timezone.localtime(timezone=LIMA)
    hoy = ahora.date()
    preguntas = [linea.strip() for linea in conv.preguntas.splitlines() if linea.strip()]
    if ahora.hour < 12 or not preguntas or conv.pregunta_fecha == hoy:
        return
    with transaction.atomic():
        if Conversacion.objects.filter(pk=conv.pk, pregunta_n=conv.pregunta_n).exclude(pregunta_fecha=hoy).update(
                pregunta_fecha=hoy, pregunta_n=F("pregunta_n") + 1):
            Mensaje.objects.create(
                conversacion=conv, tipo=Mensaje.Tipo.SISTEMA, texto=preguntas[conv.pregunta_n % len(preguntas)],
            )


def _id(valor):
    try:
        n = int(valor)
        return n if 0 < n <= 2**63 - 1 else 0
    except (TypeError, ValueError):
        return 0


@_noindex
@require_safe
def sala(request):
    conv = el_grupo()
    usuario = request.user
    participante = _participante(conv, usuario)
    fetch = "desde" in request.GET and request.headers.get("X-Requested-With") == "fetch"
    if not _acceso(conv, usuario, participante):
        if fetch:
            return JsonResponse({"mensajes": [], "ocultos": [], "cuantos": 0})
        if conv.publico and not usuario.is_authenticated:
            return redirect(_volver(resolve_url(settings.LOGIN_URL)))
        return render(request, "chat/grupo.html", {"cerrado": True, "conv": conv})
    _pregunta_del_dia(conv)
    visibles = _visibles(conv, usuario)
    solo_avisos = request.GET.get("ver") == "avisos"
    lista = visibles.filter(tipo=Mensaje.Tipo.AVISO) if solo_avisos else visibles
    perfiles = Perfil.objects.publicos().order_by("pk")
    lista = lista.select_related("autor", "aviso", "aviso__zona", "post", "responde_a__autor", "responde_a__post")
    lista = lista.prefetch_related(
        Prefetch("autor__perfiles", queryset=perfiles, to_attr="perfiles_chat"),
        Prefetch("responde_a__autor__perfiles", queryset=perfiles, to_attr="perfiles_chat"),
    )
    if fetch:
        desde = _id(request.GET.get("desde"))
        mensajes = list(lista.filter(pk__gt=desde).order_by("pk")[:50]) if desde else list(reversed(
            lista.order_by("-pk")[:50],
        ))
    else:
        mensajes = list(reversed(lista.order_by("-pk")[:50]))
    _presentar(visibles, mensajes)
    if participante and mensajes:
        ultimo = max(m.creado for m in mensajes)
        leido = participante.ultimo_leido or participante.creado
        if ultimo > leido:
            conv.participantes.filter(pk=participante.pk).filter(
                Q(ultimo_leido__isnull=True) | Q(ultimo_leido__lt=ultimo),
            ).update(ultimo_leido=ultimo)
    if fetch:
        recientes = set(conv.mensajes.order_by("-pk").values_list("pk", flat=True)[:100])
        ocultos = sorted(recientes - set(visibles.filter(pk__in=recientes).values_list("pk", flat=True)))
        return JsonResponse({
            "mensajes": [
                {"id": m.pk, "html": render_to_string("chat/_mensaje_grupo.html", {"m": m, "conv": conv}, request=request)}
                for m in mensajes
            ],
            "ocultos": ocultos, "cuantos": len(mensajes),
        })
    from .views import contexto_lista  # views importa este módulo

    return render(request, "chat/grupo.html", {
        "panel": contexto_lista(usuario, abierto="grupo") if usuario.is_authenticated else None,
        "conv": conv, "mensajes": mensajes, "participante": participante, "solo_avisos": solo_avisos,
        "entrar": _volver(resolve_url(settings.LOGIN_URL)),
        "tipos_aviso": _tipos_aviso(usuario),
    })


def _tipos_aviso(usuario):
    tipos = (
        (Aviso.Tipo.TRABAJO, "Busco chamba"),
        (Aviso.Tipo.PERSONAL, "Busco personal"),
        (Aviso.Tipo.TALLER, "Busco taller"),
    )
    permitidos = Aviso.TIPOS_POR_ROL.get(usuario.rol, ()) if usuario.is_authenticated else None
    return [(tipo, nombre) for tipo, nombre in tipos if permitidos is None or tipo in permitidos]


def _volver(ruta):
    return f"{ruta}?{urlencode({'next': reverse('chat:grupo')})}"


def _identificar(request):
    if not request.user.is_authenticated:
        return JsonResponse({"entrar": _volver(resolve_url(settings.LOGIN_URL))}, status=401)
    if not celular_verificado(request.user):
        return JsonResponse({"verificar": _volver(reverse("cuentas:verificar_celular"))}, status=403)
    return None


def _error(texto, status=400, moderacion=None):
    datos = {"ok": False, "errores": [texto]}
    if moderacion:
        datos["moderador"] = moderacion
    return JsonResponse(datos, status=status)


def borrador_vigente(session):
    borrador = session.get(BORRADOR)
    if not borrador:
        return None
    if timezone.now().timestamp() - borrador["en"] >= 3600:
        session.pop(BORRADOR, None)
        return None
    return borrador


def _proponer_aviso(request, texto, tipo, numero):
    aviso = ("Oculté tu número. " if numero else "") + "Publica un aviso y te escriben en privado."
    request.session[BORRADOR] = {"texto": texto, "tipo": tipo, "en": timezone.now().timestamp()}
    if not servicios_avisos.cupo(request.user).puede:
        return {"texto": "Ya usaste tu aviso gratis. Mira los planes.",
                "acciones": [{"texto": "Ver planes", "url": reverse("avisos:planes")}]}
    consulta = urlencode({"grupo": 1, "tipo": tipo or ""})
    return {"texto": aviso, "acciones": [{"texto": "Publicar aviso", "url": f"{reverse('avisos:nuevo')}?{consulta}"}]}


def _con_falta(moderacion, falta):
    if not falta:
        return moderacion
    if moderacion:
        return {**moderacion, "texto": f"{moderacion['texto']} {falta}"}
    return {"texto": falta, "acciones": []}


def _limite_envio(participante, propios, ahora):
    if participante and participante.expulsado:
        return _error("Tu participación en el grupo está cerrada.", 403)
    if participante and participante.silenciado_hasta and participante.silenciado_hasta > ahora:
        hasta = timezone.localtime(participante.silenciado_hasta, LIMA)
        return _error(f"Podrás volver a escribir el {hasta:%d/%m a las %H:%M}.", 403)
    if propios.filter(creado__gte=ahora - timedelta(hours=1)).count() >= 20:
        return _error("Puedes enviar hasta 20 mensajes por hora.", 429)
    return None


def _reintento(propios, limpio, ahora):
    # Un «sí» o «gracias» se repite de verdad: solo cuenta como reintento si es inmediato.
    minutos = 10 if len(limpio) >= 20 else 1
    return propios.filter(texto=limpio, creado__gt=ahora - timedelta(minutes=minutos)).order_by(
        "-pk",
    ).values_list("pk", flat=True).first()


@transaction.non_atomic_requests
@_noindex
@require_POST
def enviar(request):
    error = _identificar(request)
    if error:
        return error
    conv = el_grupo()
    usuario = request.user
    participante = _participante(conv, usuario)
    if not _acceso(conv, usuario, participante):
        if not participante or not participante.expulsado:
            return _error("El grupo está abierto por invitación.", 403)
    texto = request.POST.get("texto", "").strip()
    if not 1 <= len(texto) <= 1000:
        return _error("Escribe un mensaje de 1 a 1000 caracteres.")
    propios = conv.mensajes.filter(autor=usuario, tipo=Mensaje.Tipo.TEXTO)
    visibles_propios = _visibles(conv, usuario).filter(autor=usuario, tipo=Mensaje.Tipo.TEXTO)
    limpio, oculto = moderador.limpiar(texto)
    ahora = timezone.now()
    anterior = _reintento(visibles_propios, limpio, ahora)
    if anterior:
        return JsonResponse({"ok": True, "id": anterior})
    restante = limpio.replace(moderador.NUMERO_OCULTO, "").replace(moderador.ENLACE_OCULTO, "")
    solo_contacto = not limpio or (oculto and not any(c.isalnum() for c in restante))
    decision = None
    if not solo_contacto and moderador.dudoso(limpio):
        error = _limite_envio(participante, propios, ahora)
        if error:
            return error
        if not moderador.repetido(conv, usuario, texto):
            decision = moderador.consultar_ia(conv, limpio)
    with transaction.atomic():
        participante, _ = conv.participantes.select_for_update().get_or_create(
            usuario=usuario, defaults={"silenciado": True},
        )
        ahora = timezone.now()
        anterior = _reintento(visibles_propios, limpio, ahora)
        if anterior:
            return JsonResponse({"ok": True, "id": anterior})
        error = _limite_envio(participante, propios, ahora)
        if error:
            return error
        citado = None
        if request.POST.get("responde_a"):
            citado = _visibles(conv, usuario).select_related("post").filter(pk=_id(request.POST["responde_a"])).first()
            if citado is None:
                return _error("El mensaje al que quieres responder ya no está disponible.")
        repetido = moderador.repetido(conv, usuario, texto)
        if repetido:
            falta = moderador.sancionar(participante, "repetido") if repetido.autor_id == usuario.pk else ""
            return _error("Ese mensaje ya se publicó.", moderacion=_con_falta(None, falta))
        numero = "numero" in oculto
        falta = moderador.sancionar(participante, "enlace") if "enlace" in oculto else ""
        detectado = moderador.tipo_oferta(limpio)
        tipo = detectado if detectado in Aviso.TIPOS_POR_ROL.get(usuario.rol, ()) else None
        if solo_contacto:
            moderacion = _proponer_aviso(request, limpio, tipo, numero) if numero else None
            return _error("Escribe algo más para poder publicar.", moderacion=_con_falta(moderacion, falta))
        if decision and decision["accion"] == "ocultar":
            motivo = decision["motivo"]
            if motivo in {"contacto", "insulto", "estafa"}:
                if motivo != "contacto":
                    falta = moderador.sancionar(participante, motivo)
                return _error("El moderador ocultó el mensaje.", moderacion=_con_falta(None, falta))
        if detectado:
            recientes = propios.filter(creado__gt=ahora - timedelta(days=7)).order_by("-creado")
            anterior = next((creado for texto_anterior, creado in recientes.values_list("texto", "creado")
                             if moderador.tipo_oferta(texto_anterior)), None)
            if anterior:
                fecha = timezone.localtime(anterior + timedelta(days=7), LIMA)
                moderacion = _proponer_aviso(request, limpio, tipo, numero)
                return _error(
                    f"No se envió. Ya pusiste tu oferta de esta semana; puedes poner otra el {fecha:%d/%m}. "
                    "Publícala como aviso y sale ahora.",
                    moderacion={"acciones": moderacion["acciones"]},
                )
        respuesta = None
        if conv.publico and citado and citado.tipo == Mensaje.Tipo.PREGUNTA and citado.post_id:
            post = Post.objects.select_for_update().filter(pk=citado.post_id, estado=Post.Estado.PUBLICADO).first()
            if post is None:
                return _error("La pregunta ya no está disponible.")
            respuesta = Respuesta.objects.create(post=post, autor=usuario, texto=limpio)
            Post.objects.filter(pk=post.pk).update(num_respuestas=F("num_respuestas") + 1)
        msg = conv.mensajes.create(autor=usuario, texto=limpio, responde_a=citado, respuesta=respuesta)
        moderacion = _proponer_aviso(request, limpio, tipo, numero) if numero or detectado else None
        moderacion = _con_falta(moderacion, falta)
        datos = {"ok": True, "id": msg.pk}
        if moderacion:
            datos["moderador"] = moderacion
        return JsonResponse(datos)


@_noindex
@require_POST
@login_required
def campana(request):
    conv = el_grupo()
    if not _acceso(conv, request.user, _participante(conv, request.user)):
        raise Http404()
    with transaction.atomic():
        p, _ = conv.participantes.select_for_update().get_or_create(
            usuario=request.user, defaults={"silenciado": True},
        )
        if p.expulsado:
            return _error("Tu participación en el grupo está cerrada.", 403)
        p.silenciado = not p.silenciado
        p.save(update_fields=["silenciado"])
    return JsonResponse({"ok": True, "silenciado": p.silenciado})


@_noindex
@require_POST
@login_required
def borrar(request, mensaje_id):
    conv = el_grupo()
    with transaction.atomic():
        msg = get_object_or_404(conv.mensajes.select_for_update(), pk=mensaje_id,
                                autor=request.user, tipo=Mensaje.Tipo.TEXTO)
        conv.mensajes.filter(pk=msg.pk).update(oculto=True)
        if msg.respuesta_id:
            respuesta = msg.respuesta
            if Respuesta.objects.filter(pk=respuesta.pk, estado=Post.Estado.PUBLICADO).update(estado=Post.Estado.OCULTO):
                Post.objects.filter(pk=respuesta.post_id, num_respuestas__gt=0).update(num_respuestas=F("num_respuestas") - 1)
    return JsonResponse({"ok": True})


@_noindex
@require_POST
def reportar(request, mensaje_id):
    error = _identificar(request)
    if error:
        return error
    conv = el_grupo()
    if not _acceso(conv, request.user, _participante(conv, request.user)):
        raise Http404()
    with transaction.atomic():
        msg = get_object_or_404(conv.mensajes.select_for_update(), pk=mensaje_id)
        if msg.autor_id == request.user.pk:
            return _error("No puedes reportar tu propio mensaje.")
        if not _visibles(conv, request.user).filter(pk=msg.pk).exists():
            raise Http404()
        Reporte.objects.get_or_create(
            reportante=request.user, mensaje=msg,
            defaults={"usuario_reportado_id": msg.autor_id, "motivo": request.POST.get("motivo", "").strip()[:200] or "Reporte del grupo"},
        )
        if msg.reportes.filter(reportante__creado__lte=timezone.now() - timedelta(days=7)).values("reportante").distinct().count() >= 3:
            conv.mensajes.filter(pk=msg.pk).update(oculto=True)
            transaction.on_commit(lambda: avisar_telegram(
                "Un mensaje del grupo se ocultó tras recibir tres reportes.",
                boton=("Revisar mensaje", enlace_admin("chat", "mensaje", msg.pk)),
            ))
    return JsonResponse({"ok": True})


def resumen_bandeja(usuario):
    conv = _grupos().first()
    if conv is None or not _acceso(conv, usuario, _participante(conv, usuario)):
        return None
    ultimo = _visibles(conv, usuario).select_related("autor", "post").order_by("-pk").first()
    if ultimo:
        ultimo.texto = _texto_visible(ultimo)  # la vista previa tampoco muestra celulares
    return {
        "titulo": conv.titulo,
        "ultimo": ultimo,
        "ultimo_nombre": _autor(ultimo) if ultimo else "",
        "sin_leer": servicios.nuevos_del_grupo(usuario, conversacion=conv).count(),
    }


@transaction.atomic
def anunciar(aviso):
    if not aviso.autor_id or aviso.origen != Aviso.Origen.REGISTRO or not aviso.vigente:
        return
    conv = _grupos().select_for_update().first()
    if conv is None:
        return
    tarjetas = conv.mensajes.filter(tipo=Mensaje.Tipo.AVISO)
    if tarjetas.filter(aviso=aviso).exists() or (aviso.lote_id and tarjetas.filter(aviso__lote_id=aviso.lote_id).exists()):
        return
    if tarjetas.filter(autor_id=aviso.autor_id, creado__date=timezone.localdate()).count() >= 3:
        return
    conv.mensajes.create(autor_id=aviso.autor_id, aviso=aviso, tipo=Mensaje.Tipo.AVISO,
                        texto=moderador.limpiar(aviso.titulo)[0])


def _sin_romper(funcion):
    """Publicar en Comunidad nunca falla por culpa del grupo."""
    @wraps(funcion)
    def aislada(objeto):
        try:
            with transaction.atomic():
                funcion(objeto)
        except Exception:
            log.exception("No se pudo reflejar %s en el grupo", objeto.pk)
    return aislada


def _puede_reflejar(conv, autor, texto):
    if not autor or not autor.celular_verificado or moderador.tipo_oferta(texto) is not None:
        return False
    return not conv.participantes.filter(usuario=autor).filter(
        Q(expulsado=True) | Q(silenciado_hasta__gt=timezone.now()),
    ).exists()


@_sin_romper
def reflejar_post(post):
    if post.tipo not in {Post.Tipo.PREGUNTA, Post.Tipo.RECOMENDACION}:
        return
    conv = _grupos().select_for_update().first()
    if conv:
        texto = moderador.limpiar(f"{post.titulo}\n{post.cuerpo}")[0]
        if _puede_reflejar(conv, post.autor, texto):
            conv.mensajes.get_or_create(
                post=post, defaults={"tipo": Mensaje.Tipo.PREGUNTA, "autor_id": post.autor_id, "texto": texto},
            )


@_sin_romper
def reflejar_respuesta(respuesta):
    conv = _grupos().first()
    if conv is None:
        return
    texto = moderador.limpiar(respuesta.texto)[0]
    if not _puede_reflejar(conv, respuesta.autor, texto):
        return
    citado = conv.mensajes.filter(post_id=respuesta.post_id, tipo=Mensaje.Tipo.PREGUNTA).first()
    if citado:
        conv.mensajes.get_or_create(
            respuesta=respuesta,
            defaults={"autor_id": respuesta.autor_id, "responde_a": citado, "texto": texto},
        )
