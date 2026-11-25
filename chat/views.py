from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.models import Perfil
from .forms import MensajeForm
from .models import Bloqueo, Conversacion, Mensaje, Participante, Reporte
from .servicios import conversaciones_de, marcar_leido, obtener_o_crear_directa


@login_required
def bandeja(request):
    convs = list(conversaciones_de(request.user))
    for c in convs:
        c.nombre_ui = c.nombre_para(request.user)
    return render(request, "chat/bandeja.html", {"conversaciones": convs})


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
            "texto": m.texto, "adjunto": m.adjunto.url if m.tiene_adjunto else "", "adjunto_nombre": m.adjunto_nombre,
            "creado": m.creado.strftime("%d/%m %H:%M"), "propio": m.autor_id == request.user.id,
        } for m in msgs]
        return JsonResponse({"mensajes": data})
    form = MensajeForm()
    return render(request, "chat/detalle.html", {"conv": conv, "mensajes": msgs, "form": form, "nombre_ui": conv.nombre_para(request.user)})


@login_required
@require_POST
def enviar(request, pk):
    conv = _conv_permitida(request, pk)
    otro_bloqueo = Bloqueo.objects.filter(bloqueador__in=conv.participantes.exclude(usuario=request.user).values("usuario"), bloqueado=request.user).exists()
    if otro_bloqueo:
        messages.error(request, "No puedes enviar mensajes en esta conversación.")
        return redirect("chat:detalle", pk=pk)
    form = MensajeForm(request.POST, request.FILES)
    if form.is_valid():
        msg = form.save(commit=False)
        msg.conversacion = conv
        msg.autor = request.user
        if msg.adjunto:
            msg.adjunto_nombre = msg.adjunto.name[:180]
        msg.save()
        conv.save(update_fields=["actualizado"])
    else:
        for err in form.non_field_errors():
            messages.error(request, err)
        for err in form.errors.get("adjunto", []):
            messages.error(request, err)
    return redirect("chat:detalle", pk=pk)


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
    Reporte.objects.create(reportante=request.user, mensaje=msg, usuario_reportado=msg.autor, motivo=motivo, detalle=detalle)
    messages.success(request, "Reporte enviado. Gracias por avisarnos.")
    return redirect("chat:detalle", pk=msg.conversacion_id)


@login_required
@require_POST
def bloquear(request, usuario_id):
    otro = get_object_or_404(Usuario, pk=usuario_id)
    if otro.id != request.user.id:
        Bloqueo.objects.get_or_create(bloqueador=request.user, bloqueado=otro)
        messages.success(request, "Usuario bloqueado.")
    return redirect("chat:bandeja")
