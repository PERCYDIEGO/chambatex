import re

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from django.utils.http import urlencode

from sitio.embudo import corte_con_errores, es_lista
from sitio.limites import bloqueado, excede, ip
from sitio.models import Configuracion
from sitio.politica import POLITICA_VERSION
from sitio.turnstile import verificar as verificar_turnstile

from .dispositivo import cuentas_recordadas, recordar
from .verificacion import celular_verificado
from .forms import BienvenidaForm, ClaveForm, EntrarForm, RegistroForm
from .models import Usuario, normalizar_celular
from directorio.models import Perfil


def _soporte() -> str:
    return Configuracion.actual().whatsapp_soporte


ERROR_INGRESO = "El celular o la contraseña no son correctos."


def _con_next(ruta: str, sig: str) -> str:
    return f"{ruta}?{urlencode({'next': sig})}"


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
    if es_lista(sig):
        return "Entra para ver todos los resultados"
    if sig.startswith("/avisos"):
        return "Entra para publicar o responder avisos"
    if sig.startswith("/comunidad"):
        return "Entra para participar en la comunidad"
    return "Entra a tu cuenta"


def entrar(request):
    """Celular + contraseña (24-11-2026, decisión de Percy: sin código en pantalla mientras no haya SMS)."""
    sig = _siguiente(request)
    if request.user.is_authenticated:
        return redirect(sig)
    if request.method == "POST" and not request.POST.get("clave"):
        # cuenta creada con el código de antes (sin contraseña), en su navegador de siempre: que cree su contraseña
        antigua = Usuario.objects.filter(celular=normalizar_celular(request.POST.get("celular", "")), is_active=True,
                                         is_staff=False, is_superuser=False).first()
        if antigua is not None and not antigua.has_usable_password() and antigua.pk in cuentas_recordadas(request):
            request.session["clave_antigua"] = antigua.pk
            return redirect(_con_next("/cuenta/crear-clave/", sig))
    form = EntrarForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not verificar_turnstile(request.POST.get("cf-turnstile-response"), ip(request)):
            form.add_error(None, "Confirma que eres una persona real y vuelve a intentar.")
        else:
          cel, clave = form.cleaned_data["celular"], form.cleaned_data["clave"]
          usuario = Usuario.objects.filter(celular=cel, is_active=True).first()
          # Solo cuentan los fallos. Por celular+IP frena al que adivina; por celular solo, un tope alto global
          # (si no, cualquiera bloquearía a la dueña con 8 intentos a su número). Council 24-11.
          llaves = [(f"clave:celip:{cel}:{ip(request)}", 8, 900), (f"clave:cel:{cel}", 50, 3600), (f"clave:ip:{ip(request)}", 30, 900)]
          temporal_vencida = (usuario is not None and usuario.debe_cambiar_clave and usuario.clave_temporal_hasta
                              and usuario.clave_temporal_hasta < timezone.now())
          clave_correcta = bool(clave and usuario is not None and not usuario.is_staff and not usuario.is_superuser
                                and usuario.check_password(clave))
          if any(bloqueado(k, m) for k, m, _ in llaves):
            form.add_error(None, "Hubo muchos intentos. Espera 15 minutos e inténtalo otra vez.")
          elif (usuario is not None and not usuario.has_usable_password() and not usuario.is_staff
                and usuario.pk in cuentas_recordadas(request)):
            request.session["clave_antigua"] = usuario.pk  # escribió algo en contraseña: igual que sin escribir
            return redirect(_con_next("/cuenta/crear-clave/", sig))
          elif temporal_vencida and clave_correcta:
            form.add_error(None, ERROR_INGRESO + " Tu contraseña temporal venció. Pide una nueva en «Olvidé mi contraseña».")
          elif (usuario is None or usuario.is_staff or usuario.is_superuser or temporal_vencida or not clave_correcta):
            # mismo mensaje para todo: no dice si el número existe, si es del equipo ni si no tiene contraseña
            for k, m, v in llaves:
                excede(k, m, v)
            form.add_error(None, ERROR_INGRESO)
          else:
            login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
            if usuario.debe_cambiar_clave:
                messages.info(request, "Entraste con una contraseña temporal. Crea la tuya para seguir.")
                destino = _con_next("/cuenta/clave/", sig)
            else:
                messages.success(request, f"Hola, {usuario.primer_nombre}.")
                destino = sig
            respuesta = redirect(destino)
            recordar(request, respuesta, usuario)
            return respuesta
    return render(request, "cuentas/entrar.html", {"form": form, "next": sig, "motivo": _motivo(sig),
                                                   "perfil_contacto": _perfil_contacto(sig)})


def registro(request):
    """Crear cuenta: celular + contraseña + política. Nombre y «qué soy» van después, en Bienvenida (crea la ficha)."""
    sig = _siguiente(request)
    if request.user.is_authenticated:
        return redirect(sig)
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not verificar_turnstile(request.POST.get("cf-turnstile-response"), ip(request)):
            form.add_error(None, "Confirma que eres una persona real y vuelve a intentar.")
        else:
            cel = form.cleaned_data["celular"]
            if excede(f"registro:ip:{ip(request)}", 5, 3600) or excede(f"registro:celip:{cel}:{ip(request)}", 3, 86400):
                form.add_error(None, "Se crearon muchas cuentas desde esta conexión. Espera una hora.")
            elif Usuario.objects.filter(celular=cel).exists():
                form.add_error("celular", "Ese celular ya tiene cuenta. Entra con tu contraseña o toca «Olvidé mi contraseña».")
            else:
                usuario = Usuario.objects.create_user(cel, f"Usuario {cel[-3:]}", password=form.cleaned_data["clave"],
                                                      acepto_privacidad=timezone.now(), privacidad_version=POLITICA_VERSION)
                login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
                if sig.startswith("/contactar/") or es_lista(sig):
                    # embudo 24-11-2026: si venía a escribirle a alguien o a «ver más», va directo; «¿Quién eres?» queda
                    # para después (aviso en base.html)
                    respuesta = redirect(sig)
                else:
                    messages.success(request, "Tu cuenta está creada. Ahora cuéntanos quién eres.")
                    respuesta = redirect(_con_next("/cuenta/bienvenida/", sig))
                recordar(request, respuesta, usuario)
                return respuesta
    if form.is_bound and es_lista(sig):  # error desde el corte de «ver más»: se queda en el corte
        return corte_con_errores(request, form, sig)
    return render(request, "cuentas/registro.html", {"form": form, "next": sig, "motivo": _motivo(sig),
                                                     "perfil_contacto": _perfil_contacto(sig)})


def crear_clave_antigua(request):
    """Cuenta creada con el código de antes: crea su contraseña, solo desde el navegador donde ya se usó."""
    sig = _siguiente(request)
    usuario = Usuario.objects.filter(pk=request.session.get("clave_antigua"), is_active=True,
                                     is_staff=False, is_superuser=False).first()
    if usuario is None or usuario.has_usable_password() or usuario.pk not in cuentas_recordadas(request):
        request.session.pop("clave_antigua", None)
        return redirect("cuentas:entrar")
    form = ClaveForm(request.POST or None, usuario=usuario)
    if request.method == "POST" and form.is_valid():
        usuario.set_password(form.cleaned_data["nueva"])
        usuario.save(update_fields=["password"])
        request.session.pop("clave_antigua", None)
        login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Listo, {usuario.primer_nombre}. Desde ahora entras con tu celular y esta contraseña.")
        respuesta = redirect(sig)
        recordar(request, respuesta, usuario)
        return respuesta
    return render(request, "cuentas/clave.html", {"form": form, "next": sig, "antigua": True, "usuario_clave": usuario})


@login_required
def clave(request):
    """Crear o cambiar la contraseña (también tras una contraseña temporal del Admin)."""
    sig = _siguiente(request)
    form = ClaveForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        request.user.set_password(form.cleaned_data["nueva"])
        request.user.debe_cambiar_clave = False
        request.user.clave_temporal_hasta = None
        request.user.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_hasta"])
        update_session_auth_hash(request, request.user)
        messages.success(request, "Tu contraseña quedó guardada.")
        return redirect(sig)
    return render(request, "cuentas/clave.html", {"form": form, "next": sig, "usuario_clave": request.user})


def olvide(request):
    """Sin SMS ni correo: la persona escribe al WhatsApp de atención y el equipo le da una contraseña temporal."""
    return render(request, "cuentas/olvide.html", {"soporte": _soporte()})


def _perfil_contacto(sig):
    """Si entra para escribirle a una ficha, cuál (council UX 18-11-2026: que vea a quién le va a escribir)."""
    m = re.match(r"^/contactar/ficha/(\d+)/$", sig)
    if not m:
        return None
    from directorio.models import Perfil
    return Perfil.objects.publicos().select_related("zona").filter(pk=m.group(1)).first()


@login_required
def bienvenida(request):
    """Primera vez: nombre y «Soy taller / maquinista / proveedor / marca». Así un maquinista no queda como taller
    ni con el nombre «Usuario 123». Va después del código, para que la pantalla del código siga igual para todos."""
    from avisos.models import Aviso
    rol_inicial = None if request.user.nombre.startswith("Usuario ") else request.user.rol  # cuenta nueva: que elija
    if rol_inicial == "taller" and Aviso.objects.filter(autor=request.user, tipo="personal").exists():
        rol_inicial = "taller_personal"  # vuelve a marcar «Tengo un taller y busco personal» (council UX 25-11)
    form = BienvenidaForm(request.POST or None, initial={"nombre": "" if request.user.nombre.startswith("Usuario ") else request.user.nombre,
                                                          "rol": rol_inicial})
    if request.method == "POST" and form.is_valid():
        request.user.nombre, request.user.rol = form.cleaned_data["nombre"].strip(), form.cleaned_data["rol"]
        request.user.save(update_fields=["nombre", "rol"])

        # Cada "qué hago" tiene su ficha (el cliente no: publica avisos). Un solo mensaje por camino (council UX 25-11).
        nombre = request.user.primer_nombre
        if request.user.rol in Usuario.ROLES_SIN_FICHA:
            Perfil.objects.filter(dueno=request.user).update(activo=False)  # se oculta, no se pierde (council 26-11)
            if not celular_verificado(request.user):
                messages.success(request, f"Listo, {nombre}. Falta un paso para publicar tu pedido: confirma tu celular.")
                return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': reverse('avisos:nuevo')})}")
            messages.success(request, f"Listo, {nombre}. Publica lo que necesitas en Avisos y los talleres te escriben.")
            return redirect(f"{reverse('avisos:nuevo')}")
        perfiles = Perfil.objects.filter(dueno=request.user)
        if not perfiles.exists():  # council QA: volver a Bienvenida no duplica la ficha
            Perfil.objects.create(tipo=request.user.rol, nombre=request.user.nombre, dueno=request.user)
            creada = True
        else:
            creada = False
            perfiles.filter(activo=False).update(activo=True)  # volvió de cliente/marca: recupera su ficha
            # cambió lo que hace (p. ej. de maquinista a taller): su única ficha cambia de tipo y de avatar
            if perfiles.count() == 1 and perfiles[0].tipo != request.user.rol:
                perfiles.update(tipo=request.user.rol)
                messages.info(request, f"Tu ficha ahora es de {dict(Usuario.Rol.choices).get(request.user.rol, request.user.rol).split(':')[0].lower()}.")
        if getattr(form, "busca_personal", False):  # «Tengo un taller y busco personal»: directo a publicar el aviso
            destino = f"{reverse('avisos:nuevo')}?tipo=personal"
            if not celular_verificado(request.user):
                messages.success(request, ("Tu ficha de taller ya está creada. " if creada else "")
                                 + "Para publicar «Busco personal» falta un paso: confirma tu celular.")
                return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': destino})}")
            messages.success(request, ("Tu ficha de taller ya está creada. " if creada else "") + "Ahora cuéntanos a quién buscas.")
            return redirect(destino)
        sig = _siguiente(request)
        if sig.startswith("/cuenta/"):  # el tour manda ?next=/cuenta/bienvenida/: no volver a esta misma pantalla
            sig = "/"
        if creada and sig in ("", "/"):
            # council 26-11: la ficha recién creada está vacía y no sale en búsquedas; se lleva a completarla
            if request.user.rol == "maquinista":
                messages.success(request, f"Listo, {nombre}. Estos talleres buscan personal. Completa tu perfil en Mi ficha para que te encuentren.")
                return redirect(f"{reverse('directorio:explorar', args=['talleres'])}?personal=1")
            messages.success(request, f"Listo, {nombre}. Agrega tu zona y una foto para salir en las búsquedas.")
            return redirect("directorio:mi_ficha")
        messages.success(request, f"Listo, {nombre}. Tu ficha ya está creada: complétala en Mi ficha." if creada
                         else f"Listo, {nombre}. Ya puedes usar {Configuracion.actual().nombre_sitio}.")
        return redirect(sig)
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


@login_required
def verificar_celular(request):
    """Sin SMS gratis: la verificación se hace por soporte/manual mientras se define un proveedor."""
    from sitio.models import Configuracion
    cfg = Configuracion.actual()
    wa = "".join(c for c in (cfg.whatsapp_soporte or "") if c.isdigit())
    from urllib.parse import quote
    texto = f"Hola, quiero confirmar mi celular en {cfg.nombre_sitio}. Mi número es {request.user.celular}."
    wa_link = f"https://wa.me/51{wa}?text={quote(texto)}" if len(wa) == 9 else ""
    return render(request, "cuentas/verificar_celular.html", {"next": _siguiente(request), "wa_link": wa_link, "verificado": bool(request.user.celular_verificado)})
