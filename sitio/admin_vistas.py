from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse

from cuentas.models import Usuario, normalizar_celular

from .models import SolicitudDatos


def recuperaciones(request):
    if not request.user.has_perm("sitio.change_solicituddatos"):
        raise PermissionDenied
    solicitudes = SolicitudDatos.objects.filter(detalle__icontains="Recuperar contraseña")
    pendientes = solicitudes.filter(atendido=False).count()
    total = solicitudes.count()
    solo_pendientes = request.GET.get("pendientes") == "1"
    visibles = solicitudes.filter(atendido=False) if solo_pendientes else solicitudes
    pedidos = visibles.order_by("atendido", "-creado")
    filas = []
    for pedido in pedidos:
        usuario = Usuario.objects.filter(celular=normalizar_celular(pedido.celular)).first()
        filas.append((pedido, usuario))
    if request.method == "POST":
        pedido = pedidos.filter(pk=request.POST.get("id")).first()
        if pedido is None:
            messages.error(request, "No encontramos ese pedido.")
        else:
            usuario = Usuario.objects.filter(celular=normalizar_celular(pedido.celular)).first()
            if usuario is None:
                messages.error(request, "No hay cuenta con ese celular. Confirma el número por WhatsApp antes de dar una clave.")
            else:
                return redirect(reverse("admin:cuentas_usuario_change", args=[usuario.pk]))
    return TemplateResponse(request, "admin/sitio/recuperaciones.html", {
        **admin.site.each_context(request),
        "title": "Pedidos de contraseña",
        "filas": filas,
        "pendientes": pendientes,
        "total": total,
        "solo_pendientes": solo_pendientes,
    })
