"""«Para ti» y avisos al celular (Web Push). Percy 03-12-2026, «ok» a: alertas que traigan de vuelta a la gente."""
import json
from datetime import timedelta

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.response import TemplateResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from django.urls import reverse

from . import novedades, whatsapp
from .limites import excede_usuario
from .models import Novedad, SuscripcionPush


@login_required
def para_ti(request):
    ahora = timezone.now()  # antes de consultar: lo que llegue mientras se arma la página sale la próxima vez
    desde = novedades.desde_para(request.user)
    secciones = novedades.secciones(request.user, desde)
    perfil = novedades.perfil_de(request.user)
    respuesta = render(request, "sitio/para_ti.html", {
        "secciones": secciones, "total": sum(s["n"] for s in secciones), "desde": desde,
        "ficha": novedades.mi_ficha_semana(perfil) if request.user.tiene_ficha_propia else None,
        "vapid_publico": settings.VAPID_PUBLICO, "push_beneficio": novedades.beneficio_push(request.user),
        "push_frecuencia": ("con un resumen al día, por la tarde" if request.user.rol == "maquinista" and not novedades.tiene_alerta(request.user)
                            else "como máximo cada 4 horas, de 8 a. m. a 9 p. m."),
        "push_activo": SuscripcionPush.objects.filter(usuario=request.user).exists(),
        "whatsapp_si": bool(getattr(Novedad.objects.filter(usuario=request.user).first(), "whatsapp_si", None)),
        "whatsapp_listo": whatsapp.listo(), "celular_fin": (request.user.celular or "")[-3:],
    })
    novedades.marcar_vistas(request.user, ahora)
    return respuesta


# Council (seguridad): solo servicios de avisos reales. Sin esto, una cuenta podría hacer que la PC que envía los
# avisos le pegue a una dirección interna de la red (SSRF).
HOSTS_PUSH = ("fcm.googleapis.com", "updates.push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")
MAX_SUSCRIPCIONES = 5


def endpoint_valido(endpoint):
    from urllib.parse import urlparse
    try:
        u = urlparse(endpoint)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return u.scheme == "https" and not u.port and any(host == h.lstrip(".") or (h.startswith(".") and host.endswith(h)) for h in HOSTS_PUSH)


def _datos_json(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None


@login_required
@require_POST
def push_suscribir(request):
    if excede_usuario(request.user, "push", 20, 3600):
        return JsonResponse({"ok": False, "error": "Demasiados intentos. Prueba en un rato."}, status=429)
    datos = _datos_json(request)
    if not isinstance(datos, dict):
        return HttpResponseBadRequest("json")
    endpoint = str(datos.get("endpoint") or "")
    claves = datos.get("keys") or {}
    p256dh, auth = str(claves.get("p256dh") or ""), str(claves.get("auth") or "")
    if not (endpoint_valido(endpoint) and len(endpoint) <= 500 and 20 <= len(p256dh) <= 200 and 8 <= len(auth) <= 60):
        return HttpResponseBadRequest("suscripción")
    SuscripcionPush.objects.update_or_create(endpoint=endpoint, defaults={
        "usuario": request.user, "p256dh": p256dh, "auth": auth, "fallos": 0,
        "navegador": (request.META.get("HTTP_USER_AGENT", "")[:60])})
    viejas = list(SuscripcionPush.objects.filter(usuario=request.user).order_by("-creado").values_list("pk", flat=True)[MAX_SUSCRIPCIONES:])
    if viejas:
        SuscripcionPush.objects.filter(pk__in=viejas).delete()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def push_quitar(request):
    datos = _datos_json(request) or {}
    qs = SuscripcionPush.objects.filter(usuario=request.user)
    if datos.get("endpoint"):
        qs = qs.filter(endpoint=str(datos["endpoint"]))
    qs.delete()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def avisos_whatsapp(request):
    """Prende o apaga los avisos por WhatsApp (permiso aparte, se guarda la fecha)."""
    si = request.POST.get("accion") == "si"
    Novedad.objects.update_or_create(usuario=request.user, defaults={"whatsapp_si": timezone.now() if si else None})
    messages.success(request, "Listo: te avisaremos por WhatsApp." if si else "Listo: ya no te avisaremos por WhatsApp.")
    return redirect(reverse("para_ti") + "#avisos-whatsapp")


def service_worker(request):
    """Tiene que salir de la raíz (/sw.js) para poder mostrar avisos de toda la web."""
    ruta = settings.BASE_DIR / "static" / "js" / "sw.js"
    respuesta = HttpResponse(ruta.read_text(encoding="utf-8"), content_type="application/javascript; charset=utf-8")
    respuesta["Service-Worker-Allowed"] = "/"
    respuesta["Cache-Control"] = "no-cache"
    return respuesta


# ---------- Admin: invitar a reclamar fichas (Percy 03-12-2026) ----------

def invitar_talleres(request):
    from directorio import gancho
    from directorio.models import Perfil
    if not request.user.has_perm("directorio.change_perfil"):
        raise PermissionDenied
    filas = [(p, gancho.frases(gancho.numeros(p, cache=False), tu=False, con_toques=True)) for p in gancho.candidatos(40)]
    invitadas = (Perfil.objects.filter(dueno__isnull=True, activo=True, invitado_reclamo__gt=timezone.now() - timedelta(days=14))
                 .select_related("zona").order_by("-invitado_reclamo")[:30])
    hace = timezone.now() - timedelta(days=1)
    hoy = Perfil.objects.filter(invitado_reclamo__gt=hace).count()
    return TemplateResponse(request, "admin/sitio/invitar_talleres.html", {
        **admin.site.each_context(request), "title": "Invitar a reclamar su ficha", "filas": filas, "hoy": hoy, "invitadas": invitadas})


def invitar_taller(request, pk):
    """Marca la ficha como invitada y abre WhatsApp con el mensaje listo (POST: no se marca solo con abrir un enlace)."""
    import urllib.parse

    from directorio import gancho
    from directorio.models import Perfil
    if not request.user.has_perm("directorio.change_perfil"):
        raise PermissionDenied
    if request.method != "POST":
        return redirect("sitio_invitar_talleres")
    perfil = get_object_or_404(Perfil, pk=pk, dueno__isnull=True)
    if request.POST.get("paso") == "quitar":  # respondió QUITAR: se oculta y su número no vuelve a importarse
        n = gancho.quitar(perfil)
        messages.success(request, f"Listo: se ocultó{'n' if n != 1 else ''} {n} ficha{'s' if n != 1 else ''} con ese número y no se le volverá a escribir.")
        return redirect("sitio_invitar_talleres")
    if len(perfil.whatsapp_anuncio or "") != 9:
        messages.error(request, "Esa ficha no tiene WhatsApp en su anuncio.")
        return redirect("sitio_invitar_talleres")
    base = (settings.SITIO_URL or "https://www.chambatex.pe").rstrip("/")
    Perfil.objects.filter(pk=perfil.pk).update(invitado_reclamo=timezone.now())
    # council (Ley 29733 y WhatsApp): el primer mensaje PIDE PERMISO y no lleva enlace; el enlace va si responde «sí»
    texto = gancho.texto_invitacion(perfil) if request.POST.get("paso") != "enlace" else gancho.texto_enlace(
        perfil, f"{base}{perfil.get_absolute_url()}?reclamar=1")
    return redirect(f"https://wa.me/51{perfil.whatsapp_anuncio}?text={urllib.parse.quote(texto)}")
