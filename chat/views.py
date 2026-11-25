from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
import mimetypes
import os

from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.models import Perfil
from . import realtime
from .forms import MensajeForm
from .models import Bloqueo, Conversacion, Mensaje, Participante, Reporte
from .servicios import conversaciones_de, hay_bloqueo, marcar_leido, obtener_o_crear_directa


@login_required
def bandeja(request):
    convs = list(conversaciones_de(request.user))
    leidos = dict(Participante.objects.filter(usuario=request.user, conversacion__in=convs).values_list("conversacion_id", "ultimo_leido"))
    for c in convs:
        c.nombre_ui = c.nombre_para(request.user)
        visibles = c.mensajes.filter(oculto=False)
        c.ultimo = visibles.select_related("autor").order_by("-creado", "-id").first()
        nuevos = visibles.exclude(autor=request.user)
        if leidos.get(c.pk):
            nuevos = nuevos.filter(creado__gt=leidos[c.pk])
        c.sin_leer = nuevos.count()
    convs.sort(key=lambda c: (c.sin_leer == 0,))  # primero las que tienen mensajes sin leer (sort estable)
    return render(request, "chat/bandeja.html", {"conversaciones": convs, "hoy": timezone.localdate().strftime("%Y%m%d")})


def _conv_permitida(request, pk):
    conv = get_object_or_404(Conversacion.objects.prefetch_related("participantes__usuario"), pk=pk, activa=True)
    if not conv.participantes.filter(usuario=request.user).exists():
        raise Http404()
    return conv


@login_required
def detalle(request, pk):
    conv = _conv_permitida(request, pk)
    marcar_leido(conv, request.user)
    msgs = conv.mensajes.filter(oculto=False).select_related("autor").order_by("creado", "id")
    ultimo_id = request.GET.get("desde")
    if ultimo_id and ultimo_id.isdigit():
        msgs = msgs.filter(id__gt=int(ultimo_id))
        data = [{
            "id": m.id, "autor": m.autor.primer_nombre if m.autor else "Usuario", "autor_id": m.autor_id,
            "texto": m.texto, "adjunto": reverse("chat:adjunto", args=[m.id]) if m.tiene_adjunto else "", "adjunto_nombre": m.adjunto_nombre,
            "creado": timezone.localtime(m.creado).strftime("%d/%m %H:%M"), "propio": m.autor_id == request.user.id,
            "reportar": reverse("chat:reportar", args=[m.id]),
        } for m in msgs]
        return JsonResponse({"mensajes": data})
    form = MensajeForm()
    otro = conv.participantes.exclude(usuario=request.user).select_related("usuario").first()
    return render(request, "chat/detalle.html", {"conv": conv, "mensajes": list(msgs), "otro": otro.usuario if otro else None,
                                                "bloqueado": hay_bloqueo(conv, request.user), "form": form, "nombre_ui": conv.nombre_para(request.user)})


@login_required
@require_POST
def enviar(request, pk):
    conv = _conv_permitida(request, pk)
    otro_bloqueo = hay_bloqueo(conv, request.user)
    if otro_bloqueo:
        if _es_fetch(request):
            return JsonResponse({"ok": False, "errores": ["No puedes enviar mensajes en esta conversación."]}, status=403)
        messages.error(request, "No puedes enviar mensajes en esta conversación.")
        return redirect("chat:detalle", pk=pk)
    form = MensajeForm(request.POST, request.FILES)
    if form.is_valid():
        msg = form.save(commit=False)
        msg.conversacion = conv
        msg.autor = request.user
        if msg.adjunto:
            nombre = getattr(form, "nombre_original", "") or os.path.basename(msg.adjunto.name)
            if msg.adjunto.name.endswith(".webp") and not nombre.lower().endswith(".webp"):
                nombre = os.path.splitext(nombre)[0][:170] + ".webp"
            msg.adjunto_nombre = nombre[:180]
        msg.save()
        conv.save(update_fields=["actualizado"])
        realtime.avisar(conv.pk)
        if _es_fetch(request):
            return JsonResponse({"ok": True, "id": msg.id})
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
    msg = get_object_or_404(Mensaje, pk=mensaje_id, oculto=False)
    if not msg.adjunto or not Participante.objects.filter(conversacion_id=msg.conversacion_id, usuario=request.user).exists():
        raise Http404()
    nombre = msg.adjunto_nombre or os.path.basename(msg.adjunto.name)
    tipo = mimetypes.guess_type(msg.adjunto.name)[0] or "application/octet-stream"
    r = FileResponse(msg.adjunto.open("rb"), content_type=tipo, as_attachment=not tipo.startswith("image/") and tipo != "application/pdf", filename=nombre)
    r["X-Content-Type-Options"] = "nosniff"
    r["Content-Security-Policy"] = "sandbox"  # un PDF o imagen nunca ejecuta código en nuestro dominio
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
@require_POST
def iniciar_aviso(request, aviso_id):
    aviso = get_object_or_404(Aviso.objects.select_related("autor"), pk=aviso_id)
    if not aviso.autor or aviso.autor_id == request.user.id:
        messages.error(request, "No puedes iniciar chat con este aviso.")
        return redirect("avisos:lista")
    conv, _, err = obtener_o_crear_directa(request.user, aviso.autor, aviso=aviso)
    if err:
        messages.error(request, err)
        return redirect("avisos:lista")
    return redirect("chat:detalle", pk=conv.pk)


@login_required
@require_POST
def iniciar_perfil(request, perfil_id):
    perfil = get_object_or_404(Perfil.objects.select_related("dueno"), pk=perfil_id)
    if not perfil.dueno or perfil.dueno_id == request.user.id:
        messages.error(request, "No puedes iniciar chat con esta ficha.")
        return redirect(perfil.get_absolute_url())
    conv, _, err = obtener_o_crear_directa(request.user, perfil.dueno, perfil=perfil)
    if err:
        messages.error(request, err)
        return redirect(perfil.get_absolute_url())
    return redirect("chat:detalle", pk=conv.pk)


@login_required
@require_POST
def reportar(request, mensaje_id):
    msg = get_object_or_404(Mensaje.objects.select_related("conversacion"), pk=mensaje_id)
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
def bloquear(request, usuario_id):
    otro = get_object_or_404(Usuario, pk=usuario_id)
    if otro.id != request.user.id:
        Bloqueo.objects.get_or_create(bloqueador=request.user, bloqueado=otro)
        messages.success(request, f"Bloqueaste a {otro.primer_nombre}. Ya no podrán escribirse.")
    return redirect("chat:bandeja")
