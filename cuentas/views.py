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

from . import sms
from .forms import BienvenidaForm, CelularForm, CodigoForm
from .models import CodigoIngreso, Usuario
from directorio.models import Perfil

ESPERA_REENVIO = 60  # segundos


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
        error = _enviar_codigo(request, form.cleaned_data["celular"])
        if error:
            form.add_error("celular", error)
        else:
            return redirect(f"/cuenta/codigo/?next={sig}")
    return render(request, "cuentas/entrar.html", {"form": form, "next": sig, "motivo": _motivo(sig)})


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
        messages.warning(request, error) if error else messages.success(request, "Te mandamos un código nuevo.")
    return redirect(f"/cuenta/codigo/?next={_siguiente(request)}")


def codigo(request):
    cel = request.session.get("ingreso_celular")
    if not cel:
        return redirect("cuentas:entrar")
    form = CodigoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ultimo = CodigoIngreso.objects.filter(celular=cel).order_by("-creado").first()
        if excede(f"otp:{cel}", 8, 900) or not ultimo or not ultimo.comprobar(form.cleaned_data["codigo"]):
            form.add_error("codigo", "El código no es correcto o ya venció. Revisa el SMS o pide otro.")
        else:
            usuario = Usuario.objects.filter(celular=cel).first()
            nuevo_sin_datos = usuario is None and not ((form.cleaned_data["nombre"] or "").strip() and form.cleaned_data["rol"])
            if usuario is None:
                nombre = (form.cleaned_data["nombre"] or "").strip() or f"Usuario {cel[-3:]}"
                usuario = Usuario.objects.create_user(cel, nombre, rol=form.cleaned_data["rol"] or Usuario.Rol.TALLER)
            if not settings.MODO_PRUEBA:  # en modo prueba el código se vio en pantalla: no prueba que el celular sea suyo
                usuario.celular_verificado = True
            usuario.acepto_privacidad = usuario.acepto_privacidad or timezone.now()
            usuario.save(update_fields=["celular_verificado", "acepto_privacidad"])
            login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
            for k in ("ingreso_celular", "ingreso_codigo_dev", "ingreso_enviado"):
                request.session.pop(k, None)
            messages.success(request, f"Hola, {usuario.primer_nombre}. " +
                             ("Entraste (versión de prueba, celular sin verificar)." if not usuario.celular_verificado
                              else "Tu celular quedó verificado."))
            if nuevo_sin_datos:  # cuenta nueva: pedimos nombre y rol en una pantalla propia, ya con sesión
                return redirect(f"/cuenta/bienvenida/?next={_siguiente(request)}")
            return redirect(_siguiente(request))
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
    logout(request)
    messages.info(request, "Cerraste sesión.")
    return redirect("/")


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
