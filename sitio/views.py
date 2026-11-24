import mimetypes

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from django.core.files.storage import storages
from django.db import connection
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render

from .forms import SolicitudDatosForm


def robots(request):
    if settings.MODO_PRUEBA:  # una URL de prueba no debe quedar en Google
        return HttpResponse("User-agent: *\nDisallow: /", content_type="text/plain")
    lineas = ["User-agent: *", "Disallow: /cuenta/", "Disallow: /contactar/", f"Disallow: /{settings.ADMIN_RUTA}/",
              f"Sitemap: {settings.SITIO_URL}/sitemap.xml"]
    return HttpResponse("\n".join(lineas), content_type="text/plain")


def salud(request):
    """Para el monitoreo del servidor: 200 si la base de datos y la caché contestan."""
    with connection.cursor() as c:
        c.execute("SELECT 1")
    cache.set("salud", 1, 10)
    return JsonResponse({"ok": cache.get("salud") == 1})


def privacidad(request):
    return render(request, "sitio/privacidad.html")


def terminos(request):
    return render(request, "sitio/terminos.html")


def datos(request):
    form = SolicitudDatosForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        solicitud = form.save()
        request.session["datos_solicitud"] = {"numero": solicitud.pk,
                                              "fecha": solicitud.creado.strftime("%d/%m/%Y")}
        return redirect("datos")
    return render(request, "sitio/datos.html", {"form": form,
                                                "acuse": request.session.pop("datos_solicitud", None)})


@staff_member_required
def privado(request, ruta):
    """Capturas de pago y pruebas de reclamo: solo el equipo las puede abrir."""
    almacen = storages["privado"]
    if ".." in ruta or not almacen.exists(ruta):
        raise Http404
    if settings.PRIVADO_X_ACCEL:  # Nginx entrega el archivo (location interna)
        r = HttpResponse()
        r["X-Accel-Redirect"] = settings.PRIVADO_X_ACCEL + ruta
        r["Content-Type"] = mimetypes.guess_type(ruta)[0] or "application/octet-stream"
        return r
    return FileResponse(almacen.open(ruta, "rb"))
