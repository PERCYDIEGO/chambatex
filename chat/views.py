from copy import copy
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from datetime import timedelta, timezone as dt_timezone
from django.db.models import Count, DateTimeField, Exists, F, OuterRef, Prefetch, Q, Subquery, prefetch_related_objects
from django.db.models.functions import Coalesce
import os

from django.http import FileResponse, Http404, HttpResponseRedirect, JsonResponse
from django.template.loader import render_to_string
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django.views.decorators.http import require_GET, require_POST

from avisos.buscador import plano
from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.contacto import MAX_POR_DIA
from directorio.models import RUTA_TIPO, Contacto, Perfil
from sitio.limites import excede_usuario
from . import grupo, realtime
from . import servicios
from .forms import MensajeForm, PropuestaForm
from .models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta, Reporte
from cuentas.verificacion import celular_verificado, pedir_verificacion
from .servicios import conversaciones_de, hay_bloqueo, marcar_leido, obtener_o_crear_directa
from .templatetags.chat_extras import mime_adjunto_chat


MAX_POR_MINUTO = 30  # mensajes por persona: nadie escribe a ese ritmo, un robot sí
ROLES_BANDEJA = {
    Usuario.Rol.TALLER: "Taller",
    Usuario.Rol.MAQUINISTA: "Maquinista",
    Usuario.Rol.PROVEEDOR: "Servicio",
    Usuario.Rol.TIENDA: "Tienda",
    Usuario.Rol.MARCA: "Marca",
    Usuario.Rol.CLIENTE: "Cliente",
    Usuario.Rol.PARTICULAR: "Particular",
}


def _verif_de(usuario):
    """Percy 07-12-2026: el sello de quien te escribe (taller, maquinista, cliente o marca)."""
    if not usuario:
        return None
    from directorio import verificacion as verif
    try:
        return verif.de_usuario(usuario)
    except Exception:  # noqa: BLE001 - el sello nunca rompe el chat
        return None


def contexto_lista(usuario, filtro="todos", q="", abierto=None):
    """Lista de chats. `abierto`: pk del chat (o «grupo») que se ve al lado; None = página Mensajes."""
    visibles = Mensaje.objects.filter(conversacion=OuterRef("pk"), oculto=False,
                                      creado__gt=Coalesce(OuterRef("eliminado_hasta"), servicios.DESDE_SIEMPRE))
    perfiles = Perfil.objects.filter(activo=True).select_related("zona", "verificacion").order_by("pk")
    bloqueos = Bloqueo.objects.filter(
        Q(bloqueador=usuario, bloqueado_id=OuterRef("usuario_id"))
        | Q(bloqueador_id=OuterRef("usuario_id"), bloqueado=usuario),
    )
    otros = Participante.objects.exclude(usuario=usuario).select_related("usuario__verificacion_cuenta").prefetch_related(
        Prefetch("usuario__perfiles", queryset=perfiles, to_attr="perfiles_chat"),
    ).annotate(bloqueado=Exists(bloqueos))
    aceptadas = Propuesta.objects.filter(conversacion=OuterRef("pk"), estado=Propuesta.Estado.ACEPTADA)
    # shortcut: la bandeja y sus filtros abarcan las 50 conversaciones más recientes.
    convs = list(conversaciones_de(usuario).prefetch_related(None).prefetch_related(
        Prefetch("participantes", queryset=otros, to_attr="otros_chat"),
    ).annotate(
        ultimo_id=Subquery(visibles.order_by("-creado", "-id").values("id")[:1]),
        tiene_trato=Exists(aceptadas),
    )[:50])
    if abierto:  # al lado de un chat, los que nadie empezó solo estorban
        convs = [c for c in convs if c.ultimo_id or c.pk == abierto]
    ids = [c.pk for c in convs]
    ultimos = Mensaje.objects.select_related("propuesta").in_bulk([c.ultimo_id for c in convs if c.ultimo_id])
    pendientes = {p.conversacion_id: p for p in Propuesta.objects.filter(
        conversacion__in=ids, estado=Propuesta.Estado.PENDIENTE,
    ).order_by()}
    leido = Participante.objects.filter(conversacion=OuterRef("conversacion"), usuario=usuario).values("ultimo_leido")[:1]
    sin_leer = dict(Mensaje.objects.filter(conversacion__in=ids, oculto=False).exclude(autor=usuario)
                    .annotate(leido=Subquery(leido, output_field=DateTimeField()))
                    .filter(Q(leido__isnull=True) | Q(creado__gt=F("leido")))
                    .order_by().values_list("conversacion").annotate(n=Count("id")))
    for c in convs:
        contraparte = next(iter(c.otros_chat), None)
        otro = contraparte.usuario if contraparte else None
        c.leido_hasta = contraparte.ultimo_leido if contraparte and not contraparte.bloqueado else None
        c.otro = otro
        c.abierto = c.pk == abierto
        c.ficha = next(iter(otro.perfiles_chat), None) if otro else None
        c.nombre_ui = servicios.nombre_de(otro) if otro else "Conversación"
        c.rol = ROLES_BANDEJA.get(otro.rol, "") if otro else ""
        c.zona = c.ficha.zona.nombre if c.ficha and c.ficha.zona_id else ""
        verif_cuenta = getattr(otro, "verificacion_cuenta", None)
        c.verificado = bool(
            (c.ficha and (c.ficha.verificado or c.ficha.verificado_docs)) or (verif_cuenta and verif_cuenta.vigente)
        )
        c.ficha_avatar = c.ficha
        if c.ficha and c.ficha.nombre != c.nombre_ui:
            # El texto alternativo del avatar también usa el nombre público del chat.
            c.ficha_avatar = copy(c.ficha)
            c.ficha_avatar.nombre = c.nombre_ui
        c.ultimo = ultimos.get(c.ultimo_id)
        c.sin_leer = sin_leer.get(c.pk, 0)
        c.pendiente = pendientes.get(c.pk)
        if c.pendiente and c.eliminado_hasta and c.pendiente.creado <= c.eliminado_hasta:
            c.pendiente = None  # quedó en la parte que eliminó: ya no puede responderla
        c.estado = ""
        if c.pendiente:
            if c.pendiente.autor_id == usuario.pk:
                c.estado = "esperando"
            elif otro and c.pendiente.autor_id == otro.pk:
                c.estado = "responder"
        elif c.tiene_trato:
            c.estado = "cerrado"
    convs.sort(key=lambda c: (c.sin_leer == 0,))  # primero las que tienen mensajes sin leer (sort estable)

    bandejas = {
        "todos": convs,
        "sin_leer": [c for c in convs if c.sin_leer],
        "responder": [c for c in convs if c.estado == "responder"],
        "cerrados": [c for c in convs if c.estado == "cerrado"],
    }
    if filtro not in bandejas:
        filtro = "todos"
    resumen = grupo.resumen_bandeja(usuario)
    grupo_sin_leer = bool(resumen and resumen["sin_leer"])
    chips = [
        ("todos", "Todos", len(convs) + bool(resumen)),
        ("sin_leer", "Sin leer", len(bandejas["sin_leer"]) + grupo_sin_leer),
        ("responder", "Por responder", len(bandejas["responder"])),
        ("cerrados", "Tratos cerrados", len(bandejas["cerrados"])),
    ]
    q = q.strip()[:80]
    consulta = plano(q)
    grupo_ui = resumen if filtro == "todos" or (filtro == "sin_leer" and grupo_sin_leer) else None
    if grupo_ui and consulta not in plano(grupo_ui["titulo"]):
        grupo_ui = None
    conversaciones = servicios.buscar_conversaciones(bandejas[filtro], consulta) if consulta else bandejas[filtro]
    tarjetas = conversaciones
    if grupo_ui:
        tarjetas = [{
            **grupo_ui,
            "es_grupo": True,
            "abierto": abierto == "grupo",
            "nombre_ui": grupo_ui["titulo"],
            "rol": "Pregunta, busca chamba o encuentra taller",
        }] + tarjetas
    return {
        "conversaciones": conversaciones, "grupo": grupo_ui, "tarjetas": tarjetas,
        "chips": chips, "filtro": filtro, "q": q, "abierto": abierto,
    }


@login_required
def bandeja(request):
    panel = contexto_lista(request.user, request.GET.get("ver", "todos"), request.GET.get("q", ""))
    return render(request, "chat/bandeja.html", {**panel, "panel": panel})


def _conv_permitida(request, pk):
    conv = get_object_or_404(Conversacion.objects.prefetch_related("participantes__usuario"),
                            pk=pk, activa=True, tipo=Conversacion.Tipo.DIRECTA)
    yo = conv.participantes.filter(usuario=request.user).first()
    if not yo:
        raise Http404()
    conv.eliminado_hasta = yo.eliminado_hasta
    return conv


def _otro_participante(conv, usuario):
    return next((p for p in conv.participantes.all() if p.usuario_id != usuario.pk), None)


@login_required
def detalle(request, pk):
    conv = _conv_permitida(request, pk)
    msgs = _mensajes(conv)
    ultimo_id = request.GET.get("desde")
    if ultimo_id and ultimo_id.isdecimal() and len(ultimo_id) < 19:
        ultimo_id = int(ultimo_id)
        nuevos = Q(id__gt=ultimo_id)
        if request.GET.get("solape") == "1":  # un id menor puede confirmarse después: el navegador descarta los que ya tiene
            nuevos |= Q(creado__gte=timezone.now() - timedelta(seconds=15))
        filas = list(msgs.filter(nuevos))
        cambio = any(m.tipo != Mensaje.Tipo.TEXTO for m in filas)
        verif = _verif_pend(conv) if cambio else []
        bloqueado = hay_bloqueo(conv, request.user)
        otro = _otro_participante(conv, request.user)
        leido_hasta = otro.ultimo_leido if otro and not bloqueado else None
        leido_id = None
        if leido_hasta:
            leido_id = (msgs.filter(autor=request.user, tipo__in=servicios.TIPOS_CITABLES, creado__lte=leido_hasta)
                        .order_by("-creado", "-id").values_list("id", flat=True).first())
        reemplazos = {m.propuesta_id for m in filas if m.tipo == Mensaje.Tipo.SISTEMA and m.propuesta_id}
        originales = {}
        for propuesta in msgs.filter(tipo=Mensaje.Tipo.PROPUESTA, propuesta_id__in=reemplazos):
            originales.setdefault(propuesta.propuesta_id, propuesta)
        _preparar_mensajes(filas + list(originales.values()), request.user)
        # El HTML de cada mensaje lo arma Django (misma plantilla que al cargar): el navegador solo lo inserta.
        data = []
        for m in filas:
            d = {"id": m.id, "propio": m.autor_id == request.user.id,
                 "html": _html(request, m, verif, leido_hasta=leido_hasta, bloqueado=bloqueado)}
            if m.tipo == Mensaje.Tipo.SISTEMA and (original := originales.get(m.propuesta_id)):
                d["reemplazar"] = {"id": original.id,
                                   "html": _html(request, original, verif, leido_hasta=leido_hasta, bloqueado=bloqueado)}
            data.append(d)
        # Un id puede llegar fuera de orden. Las palomitas comparan la fecha completa.
        r = {"mensajes": data, "leido_id": leido_id,
             "leido_hasta": leido_hasta.astimezone(dt_timezone.utc).isoformat(timespec="microseconds") if leido_id else None}
        if request.GET.get("visible") == "1":  # council QA: con la pestaña oculta no se marca como leído
            # sin mensajes nuevos también: pudieron llegar con la pestaña oculta y recién se ven al volver
            visto = filas[-1].creado if filas else msgs.filter(id__lte=ultimo_id).values_list("creado", flat=True).last()
            marcar_leido(conv, request.user, visto)
        if cambio:
            ctx = _contexto_detalle(request, conv, [], bloqueado=bloqueado)
            r["wa_html"] = render_to_string("chat/_wa.html", ctx, request=request)
            r["verif_html"] = render_to_string("chat/_verif.html", ctx, request=request)
        return JsonResponse(r)
    msgs = list(msgs)
    marcar_leido(conv, request.user, msgs[-1].creado if msgs else None)
    return _pagina_detalle(request, conv, msgs)


def _visibles(conv):
    """Mensajes que ve quien pidió la página (`_conv_permitida` deja en `conv` hasta dónde eliminó el chat)."""
    visibles = conv.mensajes.filter(oculto=False)
    return visibles.filter(creado__gt=conv.eliminado_hasta) if conv.eliminado_hasta else visibles


def _mensajes(conv):
    return _visibles(conv).select_related(
        "autor", "propuesta__autor", "responde_a__autor", "responde_a__propuesta",
    ).order_by("creado", "id")


def _extracto(m):
    texto = " ".join(m.texto.split())
    if not texto:
        if m.propuesta_id and m.tipo == Mensaje.Tipo.PROPUESTA:
            texto = f"Propuesta · {m.propuesta.que}"
        elif m.tiene_adjunto:
            texto = "Foto" if mime_adjunto_chat(m.adjunto.name).startswith("image/") else "Archivo"
        else:
            texto = m.get_tipo_display()
    return Truncator(texto).chars(80)


def _preparar_mensajes(mensajes, usuario):
    autores = []
    for m in mensajes:
        if m.tipo not in servicios.TIPOS_CITABLES:
            continue
        m.extracto = _extracto(m)
        if m.autor_id and m.autor_id != usuario.pk:
            autores.append(m.autor)
        citado = m.responde_a
        if (citado and citado.conversacion_id == m.conversacion_id and not citado.oculto
                and citado.tipo in servicios.TIPOS_CITABLES):
            m.cita = citado
            m.cita_extracto = _extracto(citado)
            if citado.autor_id and citado.autor_id != usuario.pk:
                autores.append(citado.autor)
    perfiles = Perfil.objects.filter(activo=True).only("dueno_id", "nombre").order_by("pk")
    prefetch_related_objects(autores, Prefetch("perfiles", queryset=perfiles, to_attr="perfiles_chat"))


def _html(request, m, verif_pend, *, leido_hasta=None, bloqueado=False):
    return render_to_string("chat/_mensaje.html", {
        "m": m, "user": request.user, "verif_pend": verif_pend,
        "leido_hasta": leido_hasta, "bloqueado": bloqueado,
    }, request=request)


def _verif_pend(conv):
    """Percy 03-12-2026: con una propuesta pendiente se avisa quién debe verificarse antes de cerrar el trato."""
    pendientes = conv.propuestas.filter(estado=Propuesta.Estado.PENDIENTE)
    if conv.eliminado_hasta:
        pendientes = pendientes.filter(creado__gt=conv.eliminado_hasta)
    if not pendientes.exists():
        return []
    from directorio.verificacion import pendientes_para_trato
    return pendientes_para_trato(conv)


def _inicial_propuesta(conv):
    """Contrapropuesta rápida: se precargan los datos de la última propuesta (council UX: «Pido cambios» → nueva)."""
    ultima = conv.propuestas.order_by("-creado", "-id").first()
    if not ultima or (conv.eliminado_hasta and ultima.creado <= conv.eliminado_hasta):
        return {}
    datos = {k: getattr(ultima, k) for k in ("que", "cantidad", "precio_unitario", "total", "fecha_entrega", "adelanto", "nota")}
    if datos["precio_unitario"] is not None:  # el total se recalcula del precio nuevo (si no, quedaba el total viejo)
        datos["total"] = None
    return datos


def _pagina_detalle(request, conv, mensajes, propuesta_form=None, status=200):
    # shortcut: el celular también paga las consultas de la lista aunque no la muestre; cargarla aparte si pesa.
    return render(request, "chat/detalle.html", {
        **_contexto_detalle(request, conv, mensajes, propuesta_form),
        "panel": contexto_lista(request.user, abierto=conv.pk),
    }, status=status)


def _contexto_detalle(request, conv, mensajes, propuesta_form=None, *, bloqueado=None):
    yo = next((p for p in conv.participantes.all() if p.usuario_id == request.user.pk), None)
    otro = _otro_participante(conv, request.user)
    otro_u = otro.usuario if otro else None
    ficha_otro = otro_u.perfiles.publicos().select_related("zona").first() if otro_u else None
    propios = sum(1 for m in mensajes if m.autor_id == request.user.id)
    if bloqueado is None:
        bloqueado = hay_bloqueo(conv, request.user)
    _preparar_mensajes(mensajes, request.user)
    return {"conv": conv, "ruta_chat": reverse("chat:detalle", args=[conv.pk]), "mensajes": mensajes, "otro": otro_u, "form": MensajeForm(),
            "bloqueado": bloqueado, "nombre_ui": conv.nombre_para(request.user),
            "leido_hasta": otro.ultimo_leido if otro and not bloqueado else None,
            "preguntas": servicios.preguntas_rapidas(conv, request.user) if propios < 2 else [],
            "propuesta_form": propuesta_form or PropuestaForm(initial=_inicial_propuesta(conv)),
            "abrir_propuesta": propuesta_form is not None or request.GET.get("proponer") == "1",
            "yo_comparto": bool(yo and yo.comparte_whatsapp), "otro_comparte": bool(otro and otro.comparte_whatsapp),
            "ficha_otro": ficha_otro, "rol_otro": ROLES_BANDEJA.get(otro_u.rol, "") if otro_u else "",
            "zona_otro": ficha_otro.zona.nombre if ficha_otro and ficha_otro.zona_id else "",
            "propuesta_mia": conv.propuestas.filter(estado=Propuesta.Estado.PENDIENTE, autor=request.user).exists(),
            "verif_pend": _verif_pend(conv), "verif_otro": _verif_de(otro_u), "hubo_trato": conv.propuestas.filter(estado=Propuesta.Estado.ACEPTADA).exists(),
            # Claude 27-11-2026 (council): «Reportar a X» va en el menú ⋮ y reporta su último mensaje
            "ultimo_del_otro": (_visibles(conv).filter(autor=otro_u).exclude(tipo=Mensaje.Tipo.SISTEMA)
                                .order_by("-creado", "-id").first() if otro_u else None)}


@login_required
@require_POST
def enviar(request, pk):
    conv = _conv_permitida(request, pk)
    if not celular_verificado(request.user):
        if _es_fetch(request):
            return JsonResponse({"ok": False, "errores": ["Confirma tu celular para usar el chat."]}, status=403)
        return pedir_verificacion(request, "Confirma tu celular para usar el chat.")
    otro_bloqueo = hay_bloqueo(conv, request.user)
    if otro_bloqueo:
        if _es_fetch(request):
            return JsonResponse({"ok": False, "errores": ["No puedes enviar mensajes en esta conversación."]}, status=403)
        messages.error(request, "No puedes enviar mensajes en esta conversación.")
        return redirect("chat:detalle", pk=pk)
    if excede_usuario(request.user, "chat", MAX_POR_MINUTO, 60):
        aviso = "Enviaste muchos mensajes seguidos. Espera un minuto."
        if _es_fetch(request):
            return JsonResponse({"ok": False, "errores": [aviso]}, status=429)
        messages.error(request, aviso)
        return redirect("chat:detalle", pk=pk)
    form = MensajeForm(request.POST, request.FILES)
    citado = None
    if responde_a := request.POST.get("responde_a"):
        citado = _visibles(conv).filter(pk=grupo._id(responde_a), tipo__in=servicios.TIPOS_CITABLES).select_related(
            "autor", "propuesta",
        ).first()
        if citado is None:
            form.add_error(None, "Ese mensaje ya no está disponible.")
    if form.is_valid():
        msg = form.save(commit=False)
        msg.conversacion = conv
        msg.autor = request.user
        msg.responde_a = citado
        if msg.adjunto:
            nombre = getattr(form, "nombre_original", "") or os.path.basename(msg.adjunto.name)
            if msg.adjunto.name.endswith(".webp") and not nombre.lower().endswith(".webp"):
                nombre = os.path.splitext(nombre)[0][:170] + ".webp"
            msg.adjunto_nombre = nombre[:180]
            # Se sube antes de poner la hora: si no, nace con hora vieja y quien eliminó el chat mientras subía no la ve.
            msg.adjunto.save(msg.adjunto.name, msg.adjunto.file, save=False)
            msg.creado = timezone.now()
        msg.save()
        conv.save(update_fields=["actualizado"])
        realtime.avisar(conv.pk)
        if _es_fetch(request):
            _preparar_mensajes([msg], request.user)
            return JsonResponse({"ok": True, "id": msg.id, "propio": True, "html": _html(request, msg, [])})
    else:
        errores = list(form.non_field_errors()) + list(form.errors.get("adjunto", []))
        if _es_fetch(request):
            return JsonResponse({"ok": False, "errores": errores}, status=400)
        for err in errores:
            messages.error(request, err)
    return redirect("chat:detalle", pk=pk)


def _es_fetch(request):
    return request.headers.get("X-Requested-With") == "fetch"


@login_required
def adjunto(request, mensaje_id):
    """Adjuntos del chat: están en el almacén privado y solo los abren los participantes."""
    msg = get_object_or_404(Mensaje, pk=mensaje_id, oculto=False, conversacion__tipo=Conversacion.Tipo.DIRECTA)
    mio = Participante.objects.filter(conversacion_id=msg.conversacion_id, usuario=request.user).first()
    if not msg.adjunto or mio is None or (mio.eliminado_hasta and msg.creado <= mio.eliminado_hasta):
        raise Http404()
    nombre = msg.adjunto_nombre or os.path.basename(msg.adjunto.name)
    tipo = mime_adjunto_chat(msg.adjunto.name)
    r = FileResponse(msg.adjunto.open("rb"), content_type=tipo, as_attachment=not tipo.startswith("image/") and tipo != "application/pdf", filename=nombre)
    r["X-Content-Type-Options"] = "nosniff"
    r["Content-Security-Policy"] = "sandbox"  # un PDF o imagen nunca ejecuta código en nuestro dominio
    r["Cache-Control"] = "private, no-store"
    return r


def _freno_chat(usuario):
    """Percy 25-11-2026: abrir un chat nuevo es un contacto: cuenta en el mismo tope diario que WhatsApp
    (si no, el chat servía para saltarse el freno a quien recolecta)."""
    def revisar():
        if excede_usuario(usuario, "wa", MAX_POR_DIA, 86400):
            return "Abriste muchos contactos hoy. Vuelve mañana o escríbenos si es un error."
        return None
    return revisar


def _contar_contacto(usuario, perfil=None, aviso=None):
    """El chat nuevo suma en las estadísticas del dueño («te escribieron N»), igual que tocar WhatsApp."""
    Contacto.objects.create(usuario=usuario, perfil=perfil or (aviso.perfil if aviso else None),
                            aviso_id=aviso.pk if aviso else None)


@login_required
@require_POST
def iniciar_aviso(request, aviso_id):
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para iniciar chats.")
    aviso = Aviso.vigentes().select_related("autor").filter(pk=aviso_id).first()
    if not aviso:  # oculto, pausado o vencido: igual que por WhatsApp
        messages.error(request, "Este aviso ya no está disponible.")
        return redirect("avisos:lista")
    if not aviso.autor or aviso.autor_id == request.user.id:
        messages.error(request, "No puedes iniciar chat con este aviso.")
        return redirect("avisos:lista")
    conv, nueva, err = obtener_o_crear_directa(request.user, aviso.autor, aviso=aviso, antes_de_crear=_freno_chat(request.user))
    if err:
        messages.error(request, err)
        return redirect("avisos:lista")
    if nueva:
        _contar_contacto(request.user, aviso=aviso)
    return redirect("chat:detalle", pk=conv.pk)


@login_required
@require_POST
def iniciar_perfil(request, perfil_id):
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para iniciar chats.")
    perfil = get_object_or_404(Perfil.objects.publicos().select_related("dueno"), pk=perfil_id)
    if not perfil.dueno or perfil.dueno_id == request.user.id:
        messages.error(request, "No puedes iniciar chat con esta ficha.")
        return redirect(perfil.get_absolute_url())
    conv, nueva, err = obtener_o_crear_directa(request.user, perfil.dueno, perfil=perfil, antes_de_crear=_freno_chat(request.user))
    if err:
        messages.error(request, err)
        return redirect(perfil.get_absolute_url())
    if nueva:
        _contar_contacto(request.user, perfil=perfil)
    return redirect("chat:detalle", pk=conv.pk)


@login_required
@require_POST
def reportar(request, mensaje_id):
    msg = get_object_or_404(Mensaje.objects.select_related("conversacion").exclude(autor=request.user)
                            .exclude(tipo=Mensaje.Tipo.SISTEMA), pk=mensaje_id,
                            conversacion__tipo=Conversacion.Tipo.DIRECTA)
    if not msg.conversacion.participantes.filter(usuario=request.user).exists():
        raise Http404()
    motivo = (request.POST.get("motivo") or "Reporte").strip()[:200]
    detalle = (request.POST.get("detalle") or "").strip()[:2000]
    Reporte.objects.get_or_create(reportante=request.user, mensaje=msg,
                                  defaults={"usuario_reportado": msg.autor, "motivo": motivo, "detalle": detalle})
    if _es_fetch(request):
        return JsonResponse({"ok": True})
    messages.success(request, "Reporte enviado. Gracias por avisarnos.")
    return redirect("chat:detalle", pk=msg.conversacion_id)


@login_required
@require_POST
def eliminar(request, pk):
    conv = _conv_permitida(request, pk)
    servicios.eliminar_para(conv, request.user, grupo._id(request.POST.get("visto")))
    vuelve = "" if hay_bloqueo(conv, request.user) else " Si te vuelven a escribir, aparecerá de nuevo."
    messages.info(request, "Chat eliminado." + vuelve)
    return redirect("chat:bandeja")


@login_required
@require_POST
def bloquear(request, usuario_id):
    # Solo a alguien con quien conversas: si no, probando números se sacaba el nombre de cualquier cuenta.
    mias = Participante.objects.filter(usuario=request.user, conversacion__tipo=Conversacion.Tipo.DIRECTA).values("conversacion")
    otro = get_object_or_404(Usuario.objects.filter(pk__in=Participante.objects.filter(conversacion__in=mias).values("usuario")), pk=usuario_id)
    if otro.id != request.user.id:
        Bloqueo.objects.get_or_create(bloqueador=request.user, bloqueado=otro)
        messages.success(request, f"Bloqueaste a {servicios.nombre_de(otro)}. Ya no podrán escribirse.")
    return redirect("chat:bandeja")


@login_required
@require_POST
def proponer(request, pk):
    conv = _conv_permitida(request, pk)
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para enviar propuestas.")
    if hay_bloqueo(conv, request.user):
        messages.error(request, "No puedes enviar propuestas en esta conversación.")
        return redirect("chat:detalle", pk=pk)
    form = PropuestaForm(request.POST)
    if not form.is_valid():
        return _pagina_detalle(request, conv, list(_mensajes(conv)), propuesta_form=form, status=400)
    servicios.proponer(conv, request.user, **form.cleaned_data)
    realtime.avisar(conv.pk)
    messages.success(request, "Propuesta enviada. Aquí verás cuando responda.")
    return redirect(reverse("chat:detalle", args=[pk]) + "#fin")


@login_required
@require_POST
def responder(request, propuesta_id):
    prop = get_object_or_404(Propuesta.objects.select_related("conversacion"), pk=propuesta_id)
    conv = _conv_permitida(request, prop.conversacion_id)
    if not celular_verificado(request.user):  # igual que enviar y proponer (council 29-11)
        return pedir_verificacion(request, "Confirma tu celular para responder propuestas.")
    if hay_bloqueo(conv, request.user):
        messages.error(request, "No puedes responder en esta conversación.")
        return redirect("chat:detalle", pk=conv.pk)
    accion = request.POST.get("accion", "")
    en_vivo = accion == "aceptar" and _es_fetch(request)
    error = servicios.responder(prop, request.user, accion, (request.POST.get("motivo") or "").strip())
    if error:
        if en_vivo:
            return JsonResponse({"ok": False, "error": error}, status=400)
        messages.error(request, error)
    else:
        realtime.avisar(conv.pk)
        if en_vivo:
            return JsonResponse({"ok": True})
        if accion == "aceptar":
            messages.success(request, "¡Trato cerrado! Lo encuentras en «Mis tratos».")
    return redirect(reverse("chat:detalle", args=[conv.pk]) + "#fin")


@login_required
@require_POST
def compartir_whatsapp(request, pk):
    conv = _conv_permitida(request, pk)
    if hay_bloqueo(conv, request.user):
        raise Http404()
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para compartir tu WhatsApp.")
    servicios.compartir_whatsapp(conv, request.user)
    realtime.avisar(conv.pk)
    return redirect(reverse("chat:detalle", args=[pk]) + "#fin")


@login_required
def abrir_whatsapp(request, pk):
    """El celular nunca va en el HTML: se abre por redirección y solo si los dos aceptaron."""
    from urllib.parse import quote
    conv = _conv_permitida(request, pk)
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para abrir su WhatsApp.")
    otro = conv.participantes.exclude(usuario=request.user).select_related("usuario").first()
    yo = conv.participantes.filter(usuario=request.user).first()
    if hay_bloqueo(conv, request.user) or not (otro and yo and otro.comparte_whatsapp and yo.comparte_whatsapp):
        messages.info(request, "El WhatsApp se abre cuando los dos aceptan compartirlo.")
        return redirect("chat:detalle", pk=pk)
    celular = otro.usuario.celular or ""
    if len(celular) != 9:
        messages.info(request, "Esta persona no tiene un celular válido. Sigan por aquí.")
        return redirect("chat:detalle", pk=pk)
    texto = f"Hola {servicios.nombre_de(otro.usuario)}, te escribo por lo que conversamos en ChambaTex."
    aviso = request.GET.get("recordatorio")
    if aviso and aviso.isdigit():
        from resenas.models import RecordatorioResena
        rec = RecordatorioResena.objects.filter(pk=int(aviso), destinatario=request.user, activo=True).first()
        if rec:
            url = request.build_absolute_uri(reverse("resenas:escribir", args=[RUTA_TIPO[rec.perfil.tipo], rec.perfil.slug]))
            texto = (f"Hola {servicios.nombre_de(otro.usuario)}, cerramos un trato en ChambaTex. "
                     f"Aquí va mi reseña de {rec.perfil.nombre}: {url}")
    return HttpResponseRedirect(f"https://wa.me/51{celular}?text={quote(texto)}")


@login_required
def tratos(request):
    from resenas.models import RecordatorioResena, Resena
    lista = list(servicios.tratos_de(request.user))
    for t in lista:
        t.otro = next((p.usuario for p in t.conversacion.participantes.all() if p.usuario_id != request.user.id), None)
        t.ficha_otro = servicios.perfil_a_resenar(t, request.user)
        t.relacion = {"taller": "Les mandé a confeccionar", "maquinista": "Trabajó en mi taller",
                       "proveedor": "Contraté su servicio", "tienda": "Les compré"}.get(t.ficha_otro.tipo) if t.ficha_otro else ""

        t.resena = Resena.objects.filter(perfil=t.ficha_otro, autor=request.user).first() if t.ficha_otro else None
        t.recordatorio = RecordatorioResena.objects.filter(propuesta=t, destinatario=request.user, activo=True).first()
        t.puede_recordar_wa = bool(t.recordatorio and t.otro and t.conversacion.participantes.filter(
            comparte_whatsapp=True, usuario_id__in=[request.user.id, t.otro.id]).count() == 2)
    return render(request, "chat/tratos.html", {"tratos": lista})


@login_required
@require_GET
def realtime_token(request):
    conv = grupo._id(request.GET.get("conv"))
    if conv and Conversacion.objects.filter(pk=conv, tipo=Conversacion.Tipo.GRUPO).exists():
        raise Http404()
    return realtime.realtime_token(request)
