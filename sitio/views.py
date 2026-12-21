import logging
import mimetypes
from urllib.parse import urlencode

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.core.cache import cache
from django.core.files.storage import storages
from django.core.signing import BadSignature, SignatureExpired, loads
from django.db import connection
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .avatar import ACCESORIOOPC, FONDOOPC, GENEROOPC, LENTESOPC, PEINADOPC, PELOOPC, PIELOPC, ROPAOPC, SONRISAOPC
from .forms import SolicitudDatosForm, solo_digitos
from .limites import excede, ip
from .templatetags.chambatex import _svg_local, _svg_personaje

_AVATAR_PERMITIDOS = {
    "piel": {opcion for opcion, _ in PIELOPC}, "pelo": {opcion for opcion, _ in PELOOPC},
    "peinado": {opcion for opcion, _ in PEINADOPC}, "ropa": {opcion for opcion, _ in ROPAOPC},
    "fondo": {opcion for opcion, _ in FONDOOPC}, "lentes": {opcion for opcion, _ in LENTESOPC},
    "genero": {opcion for opcion, _ in GENEROOPC}, "sonrisa": {opcion for opcion, _ in SONRISAOPC},
    "accesorio": {opcion for opcion, _ in ACCESORIOOPC},
}


def robots(request):
    from sitio.context import es_indexable
    if not es_indexable(request):  # una URL de prueba o un dominio duplicado (vercel.app) no debe quedar en Google
        return HttpResponse("User-agent: *\nDisallow: /", content_type="text/plain")
    dominio = f"https://{settings.DOMINIO_CANONICO}" if settings.DOMINIO_CANONICO else f"{request.scheme}://{request.get_host()}"
    # Claude 01-12-2026: la ruta del admin NO va aquí (robots.txt es público y la delataba); el admin ya pide clave
    lineas = ["User-agent: *", "Disallow: /cuenta/", "Disallow: /contactar/", f"Sitemap: {dominio}/sitemap.xml"]
    return HttpResponse("\n".join(lineas), content_type="text/plain")


_RUTAS_CSRF_RECUPERABLES = frozenset({
    "/cuenta/crear-cuenta/",
    "/cuenta/entrar/",
    "/cuenta/olvide-mi-clave/",
    "/cuenta/crear-clave/",
    "/cuenta/clave/",
    "/cuenta/verificar-celular/",
})


def fallo_csrf(request, reason=""):
    """Si el token CSRF caducó, devuelve a la persona al formulario en vez de dejarla en un 403 sin salida."""
    logging.getLogger("django.security.csrf").warning("CSRF rechazado en %s: %s", request.path, reason)
    if request.method == "POST" and request.path in _RUTAS_CSRF_RECUPERABLES:
        datos = {"seguridad": "1"}
        siguiente = request.POST.get("next") or request.GET.get("next")
        if siguiente and url_has_allowed_host_and_scheme(siguiente, {request.get_host()}, require_https=request.is_secure()):
            datos["next"] = siguiente
        respuesta = HttpResponseRedirect(f"{request.path}?{urlencode(datos)}")
        respuesta.status_code = 303  # después del POST, el navegador debe pedir el formulario con GET
        return respuesta
    return render(request, "404.html", {
        "titulo_error": "No pudimos comprobar tu formulario",
        "mensaje_error": "Por seguridad, el formulario caducó. Vuelve a abrirlo y envíalo otra vez.",
        "boton_error": "Volver al inicio",
        "enlace_error": "/",
        "icono_error": "ph-shield-warning",
    }, status=403)


def salud(request):
    """Para el monitoreo del servidor: 200 si la base de datos y la caché contestan."""
    with connection.cursor() as c:
        c.execute("SELECT 1")
    cache.set("salud", 1, 10)
    return JsonResponse({"ok": cache.get("salud") == 1})


def acceso_dev_telegram(request, token):
    if not settings.DEBUG:
        raise Http404
    try:
        datos = loads(token, salt="chambatex-dev-telegram", max_age=600)
    except (BadSignature, SignatureExpired):
        raise Http404
    if str(datos.get("chat", "")) != str(settings.TELEGRAM_CHAT_ID or ""):
        raise Http404
    destino = datos.get("next", "")
    prefijo = "/{}/".format(settings.ADMIN_RUTA.strip("/"))
    if not isinstance(destino, str) or not destino.startswith(prefijo):
        raise Http404
    if not cache.add("acceso-dev-telegram:" + token, 1, 600):
        raise Http404
    from cuentas.models import Usuario
    usuario = Usuario.objects.filter(pk=datos.get("user"), is_staff=True, is_active=True).first()
    if usuario is None:
        raise Http404
    usuario.backend = "django.contrib.auth.backends.ModelBackend"
    login(request, usuario)
    return redirect(destino)


def avatar_previa(request):
    atributos = {campo: valor if valor in _AVATAR_PERMITIDOS[campo] else ""
                 for campo in _AVATAR_PERMITIDOS for valor in (request.GET.get(campo, ""),)}
    # Percy 25-11-2026: negocio (taller, servicio, tienda) = local dibujado con sus iniciales; persona = personaje
    import re
    from .avatar import NEGOCIOS
    tipo = request.GET.get("tipo", "")
    if tipo in NEGOCIOS:
        ini = re.sub(r"[^A-ZÁÉÍÓÚÑ]", "", request.GET.get("ini", "").upper())[:2] or "C"
        svg = _svg_local("vista-previa", tipo=tipo, ini=ini, **atributos)
    else:
        svg = _svg_personaje("vista-previa", **atributos)
    respuesta = HttpResponse(svg, content_type="image/svg+xml")
    respuesta["Cache-Control"] = "no-store"
    return respuesta


# Percy 02-12-2026: «7 de cada 10 se iban de la portada». Cada video lleva su enlace corto: abre la sección de lo
# que promete el video y anota red + video (WhatsApp no manda de dónde viene: salía todo como «Directo»).
DESTINO_VIDEO = {
    "chamba": ("maquinista", "/avisos/?tipo=personal"),
    "taller": ("clientes", "/avisos/?tipo=taller"),  # 08-12-2026: el video es para talleres → pedidos de clientes
    "personal": ("personal", "/maquinistas/"),
    "maquinas": ("maquinas_compra", "/maquinas/"),
    "vender": ("maquinas_venta", "/maquinas/"),
    "chambatex": ("presentacion", "/"),  # 08-12-2026: video general de presentación
}


def ir_video(request, red, video):
    from django.http import HttpResponseRedirect

    campana, destino = DESTINO_VIDEO.get(video, ("", "/"))
    union = "&" if "?" in destino else "?"
    url = f"{destino}{union}utm_source={red}&utm_medium=grupo" + (f"&utm_campaign={campana}" if campana else "")
    return HttpResponseRedirect(url)


def privacidad(request):
    return render(request, "sitio/privacidad.html")


def terminos(request):
    return render(request, "sitio/terminos.html")


def datos(request):
    para_clave = request.GET.get("motivo") == "clave" or request.POST.get("motivo") == "clave"
    if request.method == "POST" and request.POST.get("inicio") == "1" and para_clave:
        from cuentas.models import Usuario
        celular = request.POST.get("celular", "")
        usuario = Usuario.objects.filter(celular=solo_digitos(celular)).first()
        request.session["datos_inicio"] = {"celular": celular, "nombre": usuario.nombre if usuario else ""}
        return redirect(f"{reverse('datos')}?motivo=clave")
    inicial = {}
    if para_clave and request.method == "GET":
        inicio = request.session.pop("datos_inicio", {})
        inicial["celular"] = request.GET.get("celular", "") or inicio.get("celular", "")
        if inicio.get("nombre"):
            inicial["nombre"] = inicio["nombre"]
    form = SolicitudDatosForm(request.POST or None, para_clave=para_clave, initial=inicial)
    if request.method == "POST" and form.is_valid():
        celular = form.cleaned_data.get("celular", "")
        if (excede(f"datos:ip:{ip(request)}", 10, 3600)
                or (celular and excede(f"datos:cel:{celular}", 3, 3600))):
            form.add_error(None, "Enviamos muchas solicitudes desde esta conexión o desde este celular. "
                                 "Intenta en unos minutos o pide tu clave por WhatsApp al número de atención.")
        else:
            solicitud = form.save()
            request.session["datos_solicitud"] = {"numero": solicitud.pk,
                                                   "fecha": timezone.localtime(solicitud.creado).strftime("%d/%m/%Y")}
            return redirect(f"{reverse('datos')}?motivo=clave") if para_clave else redirect("datos")
    return render(request, "sitio/datos.html", {"form": form, "para_clave": para_clave,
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


def _contar_por_estado():
    from avisos.models import Aviso
    from django.db.models import Count
    return dict(
        Aviso.objects.values("estado")
        .annotate(n=Count("pk"))
        .values_list("estado", "n")
    )


def _contar_por_red():
    from avisos.models import Aviso
    from django.db.models import Count
    return dict(
        Aviso.objects.values("origen")
        .annotate(n=Count("pk"))
        .values_list("origen", "n")
    )


@require_GET
def pipeline_status(request):
    """Estado unificado del pipeline: leads, sincronización, visitas."""
    from avisos.models import Aviso
    from directorio.models import Perfil, Zona
    from django.contrib.auth import get_user_model
    from django.db.models import Count, Q
    from datetime import datetime, timedelta
    from sitio.models import VisitanteDia, PasoEmbudo
    import json

    hoy = datetime.now().date()

    # Leads totals
    total_avisos = Aviso.objects.count()

    # Por estado
    por_estado = dict(
        Aviso.objects.values("estado")
        .annotate(total=Count("pk"))
        .values_list("estado", "total")
    )

    # Por red (usando campo origen en Aviso)
    por_red = dict(
        Aviso.objects.values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )

    # Leads nuevos hoy (importados)
    nuevos_hoy = Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO, creado=hoy).count()

    # Leads por origen importado (Facebook/WhatsApp/TikTok)
    por_origen_importado = dict(
        Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO)
        .values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )

    # Visitas hoy
    vistas_hoy = VisitanteDia.objects.filter(fecha=hoy).count()

    # Por origen de visita
    por_origen_visita = dict(
        VisitanteDia.objects.filter(fecha=hoy)
        .values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )

    # Embudo hoy
    embudo_hoy = dict(
        PasoEmbudo.objects.filter(fecha=hoy, equipo=False)
        .values("paso")
        .annotate(total=Count("pk"))
        .values_list("paso", "total")
    )

    # Última sincronización (usamos el log del bot)
    # TODO: leer actualmente del log o tabla de estado
    ultima_sincronizacion = "hace 5 min"  # placeholder

    data = {
        "status": "ok",
        "fecha": hoy.isoformat(),
        "leads": {
            "total": total_avisos,
            "importados_hoy": nuevos_hoy,
            "por_estado": por_estado,
            "por_red": por_red,
            "por_origen_importado": por_origen_importado,
        },
        "visitas": {
            "hoy": vistas_hoy,
            "por_origen": por_origen_visita,
            "embudo": embudo_hoy,
        },
        "ultima_sincronizacion": ultima_sincronizacion,
        "siguiente_sincronizacion": "en 5 min",
    }
    return JsonResponse(data)


@staff_member_required
def panel_leads(request):
    """Panel unificado de leads: visualiza, filtra y gestiona leads del sistema."""
    from avisos.models import Aviso
    from directorio.models import Perfil, Zona
    from django.contrib.auth import get_user_model
    from django.db.models import Count, Q
    from datetime import datetime, timedelta
    from sitio.models import VisitanteDia, PasoEmbudo
    import json

    hoy = datetime.now().date()

    # Datos para el panel (mismo logic que la API)
    total_avisos = Aviso.objects.count()
    por_estado = dict(
        Aviso.objects.values("estado")
        .annotate(total=Count("pk"))
        .values_list("estado", "total")
    )
    por_red = dict(
        Aviso.objects.values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )
    nuevos_hoy = Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO, creado=hoy).count()
    por_origen_importado = dict(
        Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO)
        .values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )
    vistas_hoy = VisitanteDia.objects.filter(fecha=hoy).count()
    por_origen_visita = dict(
        VisitanteDia.objects.filter(fecha=hoy)
        .values("origen")
        .annotate(total=Count("pk"))
        .values_list("origen", "total")
    )
    embudo_hoy = dict(
        PasoEmbudo.objects.filter(fecha=hoy, equipo=False)
        .values("paso")
        .annotate(total=Count("pk"))
        .values_list("paso", "total")
    )

    # Datos para la API de leads
    leads_data = []
    for aviso in Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO)[:100]:  # Limit for API
        imagen = aviso.foto or lead.imagen if hasattr(lead, 'imagen') else ''
        lead_data = {
            'id': aviso.id,
            'red': aviso.origen,
            'nombre': aviso.titulo or '',
            'tipo': aviso.tipo or '',
            'texto': aviso.titulo or '',
            'contacto': aviso.contacto or '',
            'estado': aviso.estado,
            'imagen': aviso.foto or '',
            'fecha': aviso.creado.strftime('%Y-%m-%d') if aviso.creado else '',
        }
        leads_data.append(lead_data)
    
    contexto = {
        "total_avisos": total_avisos,
        "por_estado": por_estado,
        "por_red": por_red,
        "nuevos_hoy": nuevos_hoy,
        "por_origen_importado": por_origen_importado,
        "vistas_hoy": vistas_hoy,
        "por_origen_visita": por_origen_visita,
        "embudo_hoy": embudo_hoy,
        "ultima_sincronizacion": "hace 5 min",
        "siguiente_sincronizacion": "en 5 min",
        "leads_data": leads_data,
    }
    return render(request, "panel_leads.html", contexto)
