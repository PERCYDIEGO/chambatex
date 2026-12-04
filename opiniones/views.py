from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from sitio.limites import excede

from . import servicios
from .models import Opinion


def _volver(request):
    v = request.POST.get("volver") or request.GET.get("volver") or "/"
    return v if v.startswith("/") and url_has_allowed_host_and_scheme(v, {request.get_host()}) else "/"


@login_required
@require_POST
def responder(request):
    respuesta = request.POST.get("respuesta", "")
    if respuesta not in Opinion.Respuesta.values or excede(f"opinion:{request.user.pk}", 10, 3600):
        return redirect(_volver(request))
    op = Opinion.objects.create(usuario=request.user, rol=request.user.rol, respuesta=respuesta,
                                pregunta=servicios.pregunta_para(request.user))
    servicios.ya_respondio(request)
    if respuesta == Opinion.Respuesta.SI:
        servicios.avisar(op)
        messages.success(request, "¡Qué bueno! Gracias por contarnos.")
        return redirect(_volver(request))
    if respuesta == Opinion.Respuesta.CERRADO:
        return redirect(_volver(request))
    return redirect(f"/opinion/{op.pk}/?volver={_volver(request)}")


@login_required
def comentar(request, pk):
    op = get_object_or_404(Opinion, pk=pk, usuario=request.user)
    if request.method == "POST":
        op.comentario = (request.POST.get("comentario") or "").strip()[:1000]
        op.save(update_fields=["comentario"])
        servicios.avisar(op)
        messages.success(request, "Gracias. Lo leemos todo y te escribimos si podemos ayudarte.")
        return redirect(_volver(request))
    return render(request, "opiniones/comentar.html", {"op": op, "volver": _volver(request),
                                                       "nombre": servicios.primer_nombre(request.user)})
