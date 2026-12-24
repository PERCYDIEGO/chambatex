import re

from django import forms
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from django.utils.http import urlencode

from sitio.embudo import corte_con_errores, es_lista
from sitio.limites import bloqueado, excede, excede_usuario, ip
from sitio.models import Beneficio, Configuracion, InteresCurso, Invitacion
from sitio.politica import POLITICA_VERSION
from sitio.turnstile import verificar as verificar_turnstile

from .dispositivo import cuentas_recordadas, recordar
from .verificacion import celular_verificado
from .forms import BienvenidaForm, ClaveForm, EntrarForm, NombreForm, RegistroForm
from .models import Usuario, normalizar_celular
from directorio.models import Perfil


def _soporte() -> str:
    return Configuracion.actual().whatsapp_soporte


# Percy 02-12-2026: un usuario creó la cuenta con otro número e intentaba entrar con el suyo. Sin delatar si existe.
ERROR_INGRESO = "El celular o la contraseña no son correctos. Usa el mismo celular con el que creaste tu cuenta."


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
        if not verificar_turnstile(request.POST.get("cf-turnstile-response"), ip(request), request.get_host()):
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
                                and (usuario.check_password(clave)
                                     # el teclado del celular a veces deja un espacio al inicio o al final (02-12-2026)
                                     or (clave.strip() and clave.strip() != clave and usuario.check_password(clave.strip()))))
          if any(bloqueado(k, m) for k, m, _ in llaves):
            form.add_error(None, "Hubo muchos intentos. Espera 15 minutos e inténtalo otra vez.")
          elif (usuario is not None and not usuario.has_usable_password() and not usuario.is_staff
                and usuario.pk in cuentas_recordadas(request)):
            request.session["clave_antigua"] = usuario.pk  # escribió algo en contraseña: igual que sin escribir
            return redirect(_con_next("/cuenta/crear-clave/", sig))
          elif temporal_vencida and clave_correcta:
            form.add_error(None, "Tu contraseña temporal venció. Pide una nueva en «Olvidé mi contraseña».")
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
                messages.success(request, f"¡Hola, {usuario.primer_nombre}!", extra_tags="saludo")  # se pinta en includes/saludo.html
                destino = sig
            respuesta = redirect(destino)
            recordar(request, respuesta, usuario)
            return respuesta
    # Percy 02-12-2026: «entran a la web pero no se registran». Quien llega aquí por tocar un aviso o
    # «Escribir» casi siempre es nuevo: ve primero «Crear mi cuenta gratis» y debajo «¿Ya tienes cuenta?».
    # Si tocó «Entrar» (?entrar=1) o «Mi cuenta» (sin motivo) o falló su clave, ve primero el formulario.
    motivo = _motivo(sig)
    nuevo_primero = (request.method == "GET" and not request.GET.get("entrar")
                     and motivo not in ("Entra a tu cuenta", "Entra para activar tu plan"))
    return render(request, "cuentas/entrar.html", {"form": form, "next": sig, "motivo": motivo,
                                                   "nuevo_primero": nuevo_primero,
                                                   "perfil_contacto": _perfil_contacto(sig)})


def registro(request):
    """Crear cuenta: celular + contraseña + política. Nombre y «qué soy» van después, en Bienvenida (crea la ficha)."""
    sig = _siguiente(request)
    if request.user.is_authenticated:
        return redirect(sig)
    ref = request.POST.get("ref") or request.GET.get("ref") or request.session.get("ref")
    invitacion = Invitacion.valida(ref)
    if invitacion:
        request.session["ref"] = invitacion.codigo
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not verificar_turnstile(request.POST.get("cf-turnstile-response"), ip(request), request.get_host()):
            form.add_error(None, "Confirma que eres una persona real y vuelve a intentar.")
        else:
            cel = form.cleaned_data["celular"]
            if excede(f"registro:ip:{ip(request)}", 5, 3600) or excede(f"registro:celip:{cel}:{ip(request)}", 3, 86400):
                form.add_error(None, "Se crearon muchas cuentas desde esta conexión. Espera una hora.")
            elif Usuario.objects.filter(celular=cel).exists():
                form.add_error("celular", "Ese celular ya tiene cuenta. Toca «Entrar» abajo y usa tu contraseña, o «Olvidé mi contraseña».")
            else:
                provisional = next((f"Usuario {cel[-n:]}" for n in range(3, 10)
                                    if not Usuario.objects.filter(nombre__iexact=f"Usuario {cel[-n:]}").exists()), f"Usuario {cel}")
                usuario = Usuario.objects.create_user(cel, provisional, password=form.cleaned_data["clave"],
                                                      acepto_privacidad=timezone.now(), privacidad_version=POLITICA_VERSION,
                                                      ofertas_pendientes=True,
                                                      invitado_por=invitacion.invitador if invitacion else None)
                request.session.pop("ref", None)
                login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
                if sig.startswith("/contactar/") or es_lista(sig):
                    # embudo 24-11-2026: si venía a escribirle a alguien o a «ver más», va directo; «¿Quién eres?» queda
                    # para después (aviso en base.html)
                    respuesta = redirect(sig)
                else:
                    request.session["alta"] = True  # paso 1 de 3 hecho: Bienvenida y el paso 3 saben que es el alta
                    messages.success(request, "Tu cuenta está creada.")
                    respuesta = redirect(_con_next("/cuenta/bienvenida/", sig))
                recordar(request, respuesta, usuario)
                return respuesta
    if form.is_bound and es_lista(sig):  # error desde el corte de «ver más»: se queda en el corte
        return corte_con_errores(request, form, sig)
    return render(request, "cuentas/registro.html", {"form": form, "next": sig, "motivo": _motivo(sig),
                                                     "perfil_contacto": _perfil_contacto(sig),
                                                     "ref": invitacion.codigo if invitacion else ""})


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


@login_required
def beneficios(request):
    """Mis ofertas y mi enlace de referido (Percy 27-11-2026)."""
    # Claude 27-11-2026: un solo enlace por persona que sirve para todos sus invitados (antes moría con el primero)
    from urllib.parse import quote

    from sitio.beneficios import premio_referido, texto_bienvenida
    u = request.user
    invitacion = Invitacion.objects.filter(invitador=u).order_by("creado").first() or Invitacion.crear(u)
    enlace = request.build_absolute_uri(f"/cuenta/crear-cuenta/?ref={invitacion.codigo}") if invitacion else ""
    sitio = Configuracion.actual().nombre_sitio
    texto_wa = (f"Te invito a {sitio}: talleres, maquinistas, servicios, máquinas y avisos de chamba textil en un solo lugar. "
                f"Crea tu cuenta gratis aquí: {enlace}")
    invitados = Usuario.objects.filter(invitado_por=u)
    ahora = timezone.now()
    destacado = max((b.vence for b in Beneficio.resumen(u) if b.tipo == Beneficio.Tipo.DESTACADO), default=None)
    return render(request, "cuentas/beneficios.html", {
        "invitacion": invitacion, "enlace": enlace, "wa_compartir": f"https://wa.me/?text={quote(texto_wa)}",
        "invitados": invitados.count(), "verificados": invitados.filter(celular_verificado=True).count(),
        "contactos_libres": Beneficio.disponibles(u, Beneficio.Tipo.CONTACTOS),
        "postulaciones_libres": Beneficio.disponibles(u, Beneficio.Tipo.POSTULACIONES),
        "avisos_libres": Beneficio.disponibles(u, Beneficio.Tipo.AVISOS),
        "destacado_hasta": destacado if destacado and destacado > ahora else None,
        "pendiente": u.ofertas_pendientes and not u.celular_verificado, "regalo": texto_bienvenida(u.rol),
        "premio": premio_referido(u.rol), "es_taller": u.rol in ("taller", "proveedor", "tienda"),
    })


@login_required
def nombre(request):
    """Mi nombre (Claude 27-11-2026): cambia solo el nombre de la cuenta; la ficha no se toca.
    Percy 14-12-2026: al guardar la acción termina y vuelve a donde estabas (?next=), o al inicio."""
    sig = _siguiente(request)
    form = NombreForm(request.POST or None, initial={"nombre": request.user.nombre}, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        request.user.nombre = form.cleaned_data["nombre"]
        request.user.save(update_fields=["nombre"])
        messages.success(request, "Tu nombre quedó guardado.")
        return redirect(sig)
    from directorio.models import Perfil
    ficha = Perfil.objects.filter(dueno=request.user, activo=True).only("nombre", "slug", "tipo").first()
    return render(request, "cuentas/nombre.html", {"form": form, "ficha": ficha, "next": sig})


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
    form = BienvenidaForm(request.POST or None, usuario=request.user, initial={"nombre": "" if request.user.nombre.startswith("Usuario ") else request.user.nombre,
                                                          "rol": rol_inicial})
    # cuenta recién creada (o que vuelve atrás desde el paso 3): sigue en el alta de 3 pasos (council UX)
    alta = request.user.nombre.startswith("Usuario ") or bool(request.session.get("alta"))
    if request.method == "POST" and form.is_valid():
        request.user.nombre, request.user.rol = form.cleaned_data["nombre"].strip(), form.cleaned_data["rol"]
        request.user.save(update_fields=["nombre", "rol"])

        # Cada "qué hago" tiene su ficha (el cliente no: publica avisos). Un solo mensaje por camino (council UX 25-11).
        nombre = request.user.primer_nombre
        if request.user.rol in Usuario.ROLES_SIN_FICHA:
            Perfil.objects.filter(dueno=request.user).update(activo=False)  # se oculta, no se pierde (council 26-11)
            if alta:  # Claude 27-11-2026: paso 3 = escribir su pedido (el celular se confirma después)
                return redirect("cuentas:empecemos")
            destino = reverse("avisos:nuevo") + ("?tipo=venta" if request.user.rol == "particular" else "")
            que = "tu aviso" if request.user.rol == "particular" else "tu pedido"
            if not celular_verificado(request.user):
                messages.success(request, f"Listo, {nombre}. Falta un paso para publicar {que}: confirma tu celular.")
                return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': destino})}")
            messages.success(request, f"Listo, {nombre}. " + ("Publica lo que vendes o lo que buscas." if request.user.rol == "particular"
                                                              else "Publica lo que necesitas en Avisos y los talleres te escriben."))
            return redirect(destino)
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
            if alta:
                return redirect(reverse("cuentas:empecemos") + "?que=personal")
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
        if (creada or alta) and sig in ("", "/"):
            # Claude 27-11-2026: paso 3 de 3 = solo lo que falta para salir en las búsquedas (zona, foto, oficio)
            return redirect("cuentas:empecemos")
        messages.success(request, f"Listo, {nombre}. Tu ficha ya está creada: complétala en Mi ficha." if creada
                         else f"Listo, {nombre}. Ya puedes usar {Configuracion.actual().nombre_sitio}.")
        return redirect(sig)
    return render(request, "cuentas/bienvenida.html", {"form": form, "next": _siguiente(request), "alta": alta})


@login_required
def empecemos(request):
    """Paso 3 de 3 del alta (Claude 27-11-2026, flujo aprobado por Percy): lo único que necesita cada uno.
    Taller, servicio, tienda: zona y foto. Maquinista: oficio y zona. Cliente, marca o «busco personal»: su aviso;
    si aún no confirmó el celular, el aviso queda guardado y se publica solo al confirmarlo."""
    from avisos import servicios as av
    from avisos.models import Aviso
    from avisos.views import AvisoForm

    from .forms import AltaFichaForm
    from sitio.beneficios import otorgar_por_verificacion, texto_bienvenida
    u = request.user
    if request.GET.get("despues"):  # «Lo hago después»: termina el alta; Inicio le recuerda lo que falta
        request.session.pop("alta", None)
        return redirect("inicio")
    if u.nombre.startswith("Usuario "):
        return redirect("cuentas:bienvenida")
    que = request.GET.get("que") or request.POST.get("que") or ""
    perfil = u.perfiles.filter(activo=True).order_by("pk").first() if u.tiene_ficha_propia else None
    if u.rol == "particular":  # Percy 27-11-2026: solo compra o vende → su aviso «Vendo» o «Busco comprar»
        modo = "comercio"
    else:
        modo = "pedido" if u.rol in Usuario.ROLES_SIN_FICHA else ("personal" if que == "personal" and u.rol == "taller" else "ficha")
    if modo == "ficha" and perfil is None:
        perfil = Perfil.objects.create(tipo=u.rol, nombre=u.nombre, dueno=u, verificado=u.celular_verificado)

    if modo == "ficha":
        enviado = request.method == "POST"
        form = AltaFichaForm(request.POST if enviado else None, request.FILES if enviado else None, instance=perfil, tipo=perfil.tipo)
        if request.method == "POST" and form.is_valid():
            form.save()
            otorgar_por_verificacion(u)
            request.session.pop("alta", None)
            nombre = u.primer_nombre
            # Claude 27-11-2026: se dice el regalo de bienvenida y qué falta para recibirlo (antes no se anunciaba)
            if celular_verificado(u):
                regalo = " Tu regalo de bienvenida ya está en Mis ofertas."
            else:
                regalo = f" Confirma tu celular y recibes {texto_bienvenida(u.rol)}."
            if perfil.tipo == "maquinista":
                messages.success(request, f"¡Listo, {nombre}! Los talleres ya te encuentran.{regalo}")
                return redirect(f"{reverse('directorio:explorar', args=['talleres'])}?personal=1")
            if perfil.tipo == "taller":
                messages.success(request, f"¡Listo, {nombre}! Tu ficha ya sale en las búsquedas. Estos son pedidos de clientes.{regalo}")
                return redirect("/avisos/?tipo=taller")
            messages.success(request, f"¡Listo, {nombre}! Tu ficha ya sale en las búsquedas. Así te ven.{regalo}")
            return redirect(perfil.get_absolute_url())
        return render(request, "cuentas/empecemos.html", {"form": form, "modo": modo, "perfil": perfil})

    if Aviso.objects.filter(autor=u, estado=Aviso.Estado.ESPERA).exists():  # ya dejó su aviso escrito: falta confirmar
        messages.info(request, "Tu aviso ya está guardado. Confirma tu celular y se publica solo.")
        return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': '/avisos/?mios=1'})}")
    cupo = av.cupo(u)
    if not cupo.puede:
        messages.info(request, cupo.texto + " Elige un plan para seguir publicando.")
        return redirect("avisos:planes")
    if modo == "comercio":
        fijo = None
        form = AvisoForm(request.POST or None, request.FILES or None, rol=u.rol, perfil=perfil)
        form.fields["tipo"].label = "¿Qué quieres hacer?"
        form.fields["tipo"].help_text = ""
        form.fields["categoria"].initial = request.GET.get("categoria") or Aviso.Categoria.MAQUINA
        form.fields["titulo"].label = "Título"
        form.fields["titulo"].help_text = "Una línea: qué es y cómo está."
        form.fields["titulo"].widget.attrs["placeholder"] = "Ej.: Remalladora Siruba 4 hilos, operativa"
        form.fields["zona"].label = "¿En qué distrito estás?"
        form.fields["zona"].help_text = "Así te encuentran los que están cerca."
        form.fields["detalle"].label = "Algo más"
        form.fields["detalle"].required = False
        form.fields["detalle"].help_text = "Modelo, motor, años de uso, si incluye mesa. Sin celulares."
        form.fields["detalle"].widget.attrs["placeholder"] = "Ej.: Modelo DDL-8700, motor ahorrador, con mesa. 3 años de uso."
        del form.fields["pago"]
    else:
        fijo = Aviso.Tipo.PERSONAL if modo == "personal" else Aviso.Tipo.TALLER
        datos_post = None
        if request.method == "POST":  # el tipo lo fija el paso 3, no el formulario
            datos_post = request.POST.copy()
            datos_post["tipo"] = fijo.value
        form = AvisoForm(datos_post, request.FILES or None, rol=u.rol, perfil=perfil, usuario=u)
        form.fields["tipo"].choices = [(fijo.value, fijo.label)]
        form.fields["tipo"].initial = fijo.value
        form.fields["tipo"].widget = forms.HiddenInput()
        for campo in ("pago", "categoria", "tipo_maquina", "marca", "estado_item", "rubro", "precio", "imagen"):
            del form.fields[campo]  # el pedido del cliente y «Busco personal» no llevan datos de venta
    if fijo == Aviso.Tipo.TALLER:  # el ejemplo habla del pedido del cliente, no de buscar personal (council UX)
        form.fields["titulo"].label = "¿Qué prenda y cuántas?"
        form.fields["titulo"].help_text = "Una línea."
        form.fields["titulo"].widget.attrs["placeholder"] = "Ej.: Busco taller para 300 polos piqué"
        form.fields["zona"].label = "¿En qué distrito?"
        form.fields["zona"].help_text = "Dónde estás o dónde quieres el taller."
        form.fields["detalle"].label = "Algo más"
        form.fields["detalle"].required = False
        form.fields["detalle"].help_text = "Tela, tallas, para cuándo lo necesitas. Sin celulares."
        form.fields["detalle"].widget.attrs["placeholder"] = "Ej.: Algodón, tallas S a XL, para dentro de 3 semanas."
    elif fijo == Aviso.Tipo.PERSONAL:
        form.fields["titulo"].label = "Oficio que buscas"
        form.fields["titulo"].help_text = "Una línea."
        form.fields["titulo"].widget.attrs["placeholder"] = "Ej.: Busco remalladora para polos"
        form.fields["zona"].label = "¿En qué distrito es el trabajo?"
        form.fields["detalle"].label = "Algo más"
        form.fields["detalle"].required = False
    if request.method == "POST" and form.is_valid():
        if excede_usuario(u, "aviso", 20, 3600):
            form.add_error(None, "Publicaste muchos avisos seguidos. Espera un momento.")
        else:
            datos = {**form.cleaned_data}
            datos["detalle"] = datos.get("detalle") or datos["titulo"]
            verificado = celular_verificado(u)
            try:
                nuevo_aviso = av.publicar(u, perfil=perfil, **datos, **({} if verificado else {"estado": Aviso.Estado.ESPERA}))
                from avisos import muestras
                muestras.guardar(nuevo_aviso, form)  # fotos/video de la muestra (03-12-2026)
            except PermissionError as e:
                messages.warning(request, str(e))
                return redirect("avisos:planes")
            otorgar_por_verificacion(u)
            request.session.pop("alta", None)
            if perfil and not perfil.zona_id and datos.get("zona"):  # el distrito del aviso no se vuelve a pedir en Inicio
                Perfil.objects.filter(pk=perfil.pk).update(zona=datos["zona"])
            if verificado:
                messages.success(request, "¡Listo! Tu aviso ya está publicado. Te escriben por Mensajes.")
                return redirect("/avisos/?mios=1&nuevo=1")
            messages.success(request, "Tu aviso quedó guardado. Confirma tu celular por WhatsApp y se publica solo.")
            return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': '/avisos/?mios=1'})}")
    from directorio.maquinas import MARCAS
    return render(request, "cuentas/empecemos.html", {"form": form, "modo": modo, "perfil": perfil, "que": que, "marcas": MARCAS})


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
@transaction.atomic
def eliminar(request):
    """Derecho de cancelación (Ley 29733): borra la cuenta, sus reseñas, avisos y publicaciones.
    Las fichas que eran suyas quedan sin dueño y ocultas."""
    if request.method == "POST" and request.POST.get("confirmar") == "ELIMINAR":
        u = request.user
        u.perfiles.update(dueno=None, tiene_dueno=False, activo=False, latitud=None, longitud=None,
                          direccion="", mostrar_direccion=False)
        if u.celular_verificado:  # también los avisos de cursos que pidió sin entrar; sin verificar, el número puede ser ajeno
            InteresCurso.objects.filter(celular=u.celular).delete()
        from chat.models import Conversacion

        u.chat_mensajes.filter(conversacion__tipo=Conversacion.Tipo.GRUPO).update(texto="", oculto=True)
        logout(request)
        u.delete()
        messages.info(request, "Tu cuenta y tus datos fueron eliminados.")
        return redirect("/")
    return render(request, "cuentas/eliminar.html", {"error": request.method == "POST"})


@login_required
def verificar_celular(request):
    """Sin SMS gratis: la verificación se hace por soporte/manual mientras se define un proveedor."""
    cfg = Configuracion.actual()
    wa = "".join(c for c in (cfg.whatsapp_soporte or "") if c.isdigit())
    from urllib.parse import quote
    texto = f"Hola, quiero confirmar mi celular en {cfg.nombre_sitio}. Mi número es {request.user.celular}."
    wa_link = f"https://wa.me/51{wa}?text={quote(texto)}" if len(wa) == 9 else ""
    from avisos.models import Aviso
    en_espera = Aviso.objects.filter(autor=request.user, estado=Aviso.Estado.ESPERA).count()  # alta: pedido guardado
    from sitio.beneficios import texto_bienvenida
    regalo = texto_bienvenida(request.user.rol) if request.user.ofertas_pendientes else ""
    return render(request, "cuentas/verificar_celular.html", {"next": _siguiente(request), "wa_link": wa_link, "en_espera": en_espera,
                                                              "regalo": regalo,
                                                              "verificado": bool(request.user.celular_verificado)})
