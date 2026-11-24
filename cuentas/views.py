import re

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from sitio.limites import excede, ip
from sitio.models import Configuracion
from sitio.politica import POLITICA_VERSION

from . import sms
from .dispositivo import puede_entrar_con_codigo, recordar
from .forms import BienvenidaForm, CelularForm, CodigoForm
from .models import CodigoIngreso, Usuario
from directorio.models import Perfil

ESPERA_REENVIO = 60  # segundos


def _cuenta_ajena_msg() -> str:
    """Código en pantalla + número que ya tiene cuenta en otro navegador: no se abre (council 22-11-2026)."""
    soporte = Configuracion.actual().whatsapp_soporte
    ayuda = (f"escríbenos al WhatsApp {soporte[:3]} {soporte[3:6]} {soporte[6:]}" if soporte
             else "pide ayuda en «Mis datos personales», al pie de la página")
    return ("Este número ya tiene cuenta. Mientras no mandamos SMS, por seguridad solo se entra desde el celular "
            f"o navegador donde se usó antes. Si cambiaste de celular, {ayuda}.")


def _siguiente(request):
    sig = request.POST.get("next") or request.GET.get("next") or "/"
    return sig if url_has_allowed_host_and_scheme(sig, {request.get_host()}, require_https=request.is_secure()) else "/"


def _motivo(sig: str) -> str:
    """Dice para qué está entrando la persona, según a dónde quería ir."""
    if "/resena/" in sig:
        return "Entra para escribir tu reseña"
    if "/contactar/" in sig or re.match(r"^/(talleres|maquinistas|proveedores|tiendas)/[-\w]+/$", sig):
        return "Entra para ver el WhatsApp y contactar"
    if "/reclamar/" in sig:
        return "Entra para reclamar tu ficha"
    if "/pagar/" in sig:
        return "Entra para activar tu plan"
    if sig.startswith("/avisos"):
        return "Entra para publicar o responder avisos"
    if sig.startswith("/comunidad"):
        return "Entra para participar en la comunidad"
    return "Entra con tu celular"


def _enviar_codigo(request, cel) -> str | None:
    """Envía un código. Devuelve un texto de error si no se puede."""
    if excede(f"sms:cel:{cel}", 3, 3600) or excede(f"sms:ip:{ip(request)}", 10, 3600):
        return "Pediste muchos códigos. Espera una hora e inténtalo otra vez."
    if excede("sms:global", settings.SMS_TOPE_DIARIO, 86400):
        return "Estamos recibiendo demasiados pedidos. Inténtalo en un rato."
    _, codigo = CodigoIngreso.nuevo(cel)
    sms.enviar(cel, f"Tu código de {Configuracion.actual().nombre_sitio} es {codigo}. No lo compartas.")
    request.session["ingreso_celular"] = cel
    request.session["ingreso_enviado"] = timezone.now().timestamp()
    if settings.OTP_MOSTRAR_EN_PANTALLA:
        request.session["ingreso_codigo_dev"] = codigo
    return None


def entrar(request):
    sig = _siguiente(request)
    form = CelularForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cel = form.cleaned_data["celular"]
        if not puede_entrar_con_codigo(request, Usuario.objects.filter(celular=cel).first()):
            error = _cuenta_ajena_msg()
        else:
            error = _enviar_codigo(request, cel)
        if error:
            form.add_error("celular", error)
        else:
            return redirect(f"/cuenta/codigo/?next={sig}")
    return render(request, "cuentas/entrar.html", {"form": form, "next": sig, "motivo": _motivo(sig),
                                                   "perfil_contacto": _perfil_contacto(sig)})


def _perfil_contacto(sig):
    """Si entra para escribirle a una ficha, cuál (council UX 18-11-2026: que vea a quién le va a escribir)."""
    m = re.match(r"^/contactar/ficha/(\d+)/$", sig)
    if not m:
        return None
    from directorio.models import Perfil
    return Perfil.objects.publicos().select_related("zona").filter(pk=m.group(1)).first()


@require_POST
def reenviar(request):
    cel = request.session.get("ingreso_celular")
    if not cel:
        return redirect("cuentas:entrar")
    falta = ESPERA_REENVIO - (timezone.now().timestamp() - request.session.get("ingreso_enviado", 0))
    if falta > 0:
        messages.info(request, f"Espera {int(falta) + 1} segundos para pedir otro código.")
    else:
        error = _enviar_codigo(request, cel)
        if error:
            messages.warning(request, error)
        else:
            messages.success(request, "Hay un código nuevo en esta pantalla." if settings.OTP_MOSTRAR_EN_PANTALLA
                             else "Te mandamos un código nuevo.")
    return redirect(f"/cuenta/codigo/?next={_siguiente(request)}")


def codigo(request):
    cel = request.session.get("ingreso_celular")
    if not cel:
        return redirect("cuentas:entrar")
    inicial = {"codigo": request.session.get("ingreso_codigo_dev")} if settings.OTP_MOSTRAR_EN_PANTALLA else None
    form = CodigoForm(request.POST or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        ultimo = CodigoIngreso.objects.filter(celular=cel).order_by("-creado").first()
        if excede(f"otp:{cel}", 8, 900) or not ultimo or not ultimo.comprobar(form.cleaned_data["codigo"]):
            origen = "Revisa el código en pantalla" if settings.OTP_MOSTRAR_EN_PANTALLA else "Revisa el SMS"
            form.add_error("codigo", f"El código no es correcto o ya venció. {origen} o pide otro.")
        elif not puede_entrar_con_codigo(request, Usuario.objects.filter(celular=cel).first()):
            form.add_error(None, _cuenta_ajena_msg())
        else:
            usuario = Usuario.objects.filter(celular=cel).first()
            nuevo_sin_datos = usuario is None and not ((form.cleaned_data["nombre"] or "").strip() and form.cleaned_data["rol"])
            if usuario is None:
                nombre = (form.cleaned_data["nombre"] or "").strip() or f"Usuario {cel[-3:]}"
                usuario = Usuario.objects.create_user(cel, nombre, rol=form.cleaned_data["rol"] or Usuario.Rol.TALLER)
            if not settings.OTP_MOSTRAR_EN_PANTALLA:
                usuario.celular_verificado = True
            usuario.acepto_privacidad = usuario.acepto_privacidad or timezone.now()
            usuario.privacidad_version = POLITICA_VERSION
            usuario.save(update_fields=["celular_verificado", "acepto_privacidad", "privacidad_version"])
            login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
            for k in ("ingreso_celular", "ingreso_codigo_dev", "ingreso_enviado"):
                request.session.pop(k, None)
            if usuario.celular_verificado:
                aviso = "Tu celular quedó verificado."
            elif settings.OTP_MOSTRAR_EN_PANTALLA:
                aviso = "Entraste, pero el código se mostró en pantalla: tu celular no queda verificado."
            else:
                aviso = "Entraste con tu celular sin verificar."
            messages.success(request, f"Hola, {usuario.primer_nombre}. {aviso}")
            destino = (f"/cuenta/bienvenida/?next={_siguiente(request)}" if nuevo_sin_datos  # cuenta nueva: nombre y rol aparte
                       else _siguiente(request))
            respuesta = redirect(destino)
            recordar(request, respuesta, usuario)
            return respuesta
    falta = max(0, int(ESPERA_REENVIO - (timezone.now().timestamp() - request.session.get("ingreso_enviado", 0))))
    return render(request, "cuentas/codigo.html", {
        "form": form, "celular": cel, "codigo_dev": request.session.get("ingreso_codigo_dev"),
        "next": _siguiente(request), "espera": falta})


@login_required
def bienvenida(request):
    """Primera vez: nombre y «Soy taller / maquinista / proveedor / marca». Así un maquinista no queda como taller
    ni con el nombre «Usuario 123». Va después del código, para que la pantalla del código siga igual para todos."""
    form = BienvenidaForm(request.POST or None, initial={"nombre": "" if request.user.nombre.startswith("Usuario ") else request.user.nombre,
                                                          "rol": request.user.rol})
    if request.method == "POST" and form.is_valid():
        request.user.nombre, request.user.rol = form.cleaned_data["nombre"].strip(), form.cleaned_data["rol"]
        request.user.save(update_fields=["nombre", "rol"])

        # Cada "qué soy" se abre su ficha propia (marca y cliente entregan, no publican).
        if request.user.rol in Usuario.ROLES_SIN_FICHA:
            messages.info(request, "Marca o cliente: no abre ficha. Puedes publicar avisos en Comunidad y contactar a talleres/proveedores acá.")
        else:
            Perfil.objects.create(tipo=request.user.rol, nombre=request.user.nombre, dueno=request.user)
            messages.success(request, f"{request.user.primer_nombre}, tu ficha ya está creada. Llena los datos en Directorio → Tu ficha:")
        messages.success(request, f"Listo, {request.user.primer_nombre}. Ya puedes usar {Configuracion.actual().nombre_sitio}.")
        return redirect(_siguiente(request))
    return render(request, "cuentas/bienvenida.html", {"form": form, "next": _siguiente(request)})


@require_POST
def salir(request):
    usuario = request.user
    logout(request)
    messages.info(request, "Cerraste sesión.")
    respuesta = redirect("/")
    if usuario.is_authenticated:  # que pueda volver a entrar desde este navegador
        recordar(request, respuesta, usuario)
    return respuesta


@login_required
def eliminar(request):
    """Derecho de cancelación (Ley 29733): borra la cuenta, sus reseñas, avisos y publicaciones.
    Las fichas que eran suyas quedan sin dueño y ocultas."""
    if request.method == "POST" and request.POST.get("confirmar") == "ELIMINAR":
        u = request.user
        u.perfiles.update(dueno=None, tiene_dueno=False, activo=False)
        logout(request)
        u.delete()
        messages.info(request, "Tu cuenta y tus datos fueron eliminados.")
        return redirect("/")
    return render(request, "cuentas/eliminar.html", {"error": request.method == "POST"})
