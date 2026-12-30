"""Contacto por WhatsApp sin poner el celular en el HTML.

El botón apunta a /contactar/...; aquí se exige cuenta, se limita cuántos contactos
abre una persona por día (frena a quien quiere recolectar celulares), se registra
el contacto (estadística para el dueño) y recién entonces se redirige a WhatsApp."""
import re
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from avisos.models import Aviso
from sitio.limites import excede_usuario
from sitio.models import Beneficio, Configuracion

from .models import Contacto, Perfil

MAX_POR_DIA = 40


def _whatsapp(celular: str, texto: str):
    return redirect(f"https://wa.me/51{celular}?text={quote(texto)}")


def _freno(request, volver):
    if excede_usuario(request.user, "wa", MAX_POR_DIA, 86400):
        messages.warning(request, "Abriste muchos contactos hoy. Vuelve mañana o escríbenos si es un error.")
        return redirect(volver)
    return None


def _listo(request, nombre, boton, volver, detalle="", sobre=""):
    """Vuelve de entrar o crear cuenta (GET): pantalla con un solo botón que hace el POST (council embudo 09-12-2026;
    antes respondía 405 en blanco y se perdía el contacto)."""
    return render(request, "directorio/contactar_listo.html", {"nombre": nombre, "boton": boton, "volver": volver,
                                                                "detalle": detalle, "sobre": sobre})


@login_required
@require_http_methods(["GET", "POST"])
def perfil(request, pk):
    p = get_object_or_404(Perfil.objects.publicos().select_related("dueno", "zona"), pk=pk)
    if p.dueno_id == request.user.id:
        return redirect(p)
    if request.method == "GET":
        if len((p.dueno.celular if p.dueno_id else p.whatsapp_anuncio) or "") != 9:  # council UX: no prometer WhatsApp sin número
            messages.info(request, "Esta ficha no tiene WhatsApp. Puedes escribirle por Mensajes o ver otras.")
            return redirect(p)
        sobre = " ".join(str(request.GET.get("sobre") or "").split())[:80]
        boton = ("Postular por WhatsApp" if p.busca_personal_visible else
                 "Ofrecerle trabajo por WhatsApp" if p.tipo == "maquinista" else "Abrir su WhatsApp")
        detalle = " · ".join(x for x in (sobre, p.get_tipo_display(), p.zona.nombre if p.zona_id else "") if x)
        return _listo(request, p.titulo_publico, boton, p.get_absolute_url(), detalle, sobre)
    # con dueño: su celular; sin dueño: el WhatsApp que puso en su anuncio público (Percy 18-11-2026)
    celular = p.dueno.celular if p.dueno_id else p.whatsapp_anuncio
    if len(celular or "") != 9:
        raise Http404
    freno = _freno(request, p.get_absolute_url())
    if freno:
        return freno
    Contacto.objects.create(usuario=request.user, perfil=p)
    sitio = Configuracion.actual().nombre_sitio
    # Percy 19-11-2026: catálogo de la tienda: «Preguntar por esta máquina» lleva el producto en el mensaje
    sobre = " ".join(str(request.POST.get("sobre") or request.GET.get("sobre") or "").split())[:80]
    if sobre:  # solo si es uno de SUS productos (council 19-11-2026: no texto libre con el nombre del sitio)
        from sitio.templatetags.chambatex import producto_venta
        if sobre not in {producto_venta(e.get("texto")) for e in (p.enlaces or [])}:
            sobre = ""
    if sobre and p.tipo in ("tienda", "proveedor"):
        return _whatsapp(celular, f"Hola, vi tu anuncio de {sobre}. ¿Sigue disponible? (Te encontré en {sitio})")
    if p.dueno_id:
        texto = (f"Hola {p.nombre}, vi tu ficha en {sitio}. " +
                 ("Tengo trabajo para ti." if p.tipo == "maquinista" else "Quiero cotizar."))
    elif p.tipo == "taller" and p.busca_personal_vigente and p.busca_personal.exists():
        puesto = ", ".join(e.nombre.lower() for e in p.busca_personal.all()) or "personal"
        zona = f" en {p.zona.nombre}" if p.zona_id else ""
        texto = (f"Hola, vi tu anuncio buscando {puesto}{zona}. Tengo experiencia y estoy disponible. "
                 f"¿Sigue el puesto? (Te encontré en {sitio})")
    else:
        texto = f"Hola, vi tu anuncio ({p.titulo_publico}). Quisiera más información. (Te encontré en {sitio})"
    return _whatsapp(celular, texto)


@login_required
@require_http_methods(["GET", "POST"])
def facebook(request, pk):
    """Maquinista de Facebook sin número (Percy 19-11-2026): se le escribe por mensaje.
    Percy 01-12-2026: abre DIRECTO su Messenger (m.me) con el mensaje listo (además el botón lo copia, por si
    Messenger no lo rellena). Igual que WhatsApp: pide cuenta, frena a quien recolecta y registra el contacto."""
    p = get_object_or_404(Perfil.objects.publicos(), pk=pk)
    if not p.tiene_facebook:  # valida el enlace (nunca redirige a otra web) y que no tenga dueño
        raise Http404
    if request.method == "GET":  # vuelve de entrar/crear cuenta: un GET no abre nada (CSRF); un toque más en la ficha
        boton = "Ofrecerle trabajo por Messenger" if p.tipo == "maquinista" else "Escribirle por Messenger"
        messages.success(request, f"Listo, ya entraste. Toca «{boton}» y se abre su Messenger con el mensaje escrito.")
        return redirect(f"{p.get_absolute_url()}#contactar")
    freno = _freno(request, p.get_absolute_url())
    if freno:
        return freno
    Contacto.objects.create(usuario=request.user, perfil=p)
    return redirect(messenger_url(p, texto_facebook(p, request.user)))


def texto_facebook(p, usuario=None):
    """El speech para el maquinista: sin su nombre (el de Facebook puede no ser el suyo) y con el oficio del anuncio."""
    sitio = Configuracion.actual().nombre_sitio
    nombre = getattr(usuario, "nombre", "") or ""
    soy = f" Soy {nombre}." if nombre and not nombre.startswith("Usuario ") else ""
    oficio = p.titulo_publico
    oficio = oficio[:1].lower() + oficio[1:]
    if p.tipo != "maquinista":  # vendedores de máquinas, tiendas, servicios (marketplace): no es una oferta de trabajo
        return f"Hola, vi tu anuncio ({oficio}). ¿Sigue disponible?{soy} Te encontré en {sitio} (www.chambatex.pe)."
    return (f"Hola, vi tu publicación buscando trabajo ({oficio}).{soy} Tengo trabajo en mi taller. "
            f"¿Sigues disponible? Te encontré en {sitio} (www.chambatex.pe).")


def messenger_url(p, texto):
    """m.me/<id o usuario>: en el celular abre la app de Messenger y en la PC el chat. Solo perfiles ya validados
    con PERFIL_FB (nunca otra web)."""
    m = re.match(r"^https://www\.facebook\.com/(?:profile\.php\?id=)?([A-Za-z0-9.]+)$", p.facebook_perfil or "")
    if not m:
        return p.facebook_perfil
    return f"https://m.me/{m.group(1)}?text={quote(texto)}"


@login_required
@require_http_methods(["GET", "POST"])
def aviso(request, pk):
    a = get_object_or_404(Aviso.vigentes().select_related("autor", "perfil__dueno", "zona"), pk=pk)
    if a.autor_id and a.autor_id == request.user.id:
        return redirect("/avisos/?mios=1")
    if request.method == "GET":
        if a.autor_id:
            tiene, quien = len(a.autor.celular or "") == 9, a.autor.nombre
        elif a.perfil_id:
            tiene = len((a.perfil.dueno.celular if a.perfil.dueno_id else a.perfil.whatsapp_anuncio) or "") == 9
            quien = a.perfil.titulo_publico
        else:
            tiene, quien = False, ""
        if not tiene:  # council UX: tras crear su cuenta no le prometemos un WhatsApp que no existe
            messages.info(request, "Este aviso ya no tiene WhatsApp. Mira otros avisos parecidos.")
            return redirect(f"/avisos/{a.pk}/")
        from sitio.templatetags.chambatex import sin_gritos
        titulo = sin_gritos(a.titulo)
        titulo = titulo if len(titulo) <= 60 else titulo[:60].rsplit(" ", 1)[0].rstrip(" ,.;-") + "…"
        boton = "Postular por WhatsApp" if a.tipo == Aviso.Tipo.PERSONAL else "Escribir por WhatsApp"
        detalle = " · ".join(x for x in (f"Aviso: {titulo}", a.zona.nombre if a.zona_id else "") if x)
        return _listo(request, quien or titulo, boton, f"/avisos/{a.pk}/", detalle)
    # aviso importado (sin autor): el WhatsApp que el taller puso en su anuncio, vía su ficha; nunca va en el HTML
    if a.autor_id:
        celular = a.autor.celular
    elif a.perfil_id:
        celular = a.perfil.dueno.celular if a.perfil.dueno_id else a.perfil.whatsapp_anuncio
    else:
        celular = ""
    if len(celular or "") != 9:
        raise Http404
    freno = _freno(request, "/avisos/")
    if freno:
        return freno
    beneficio = None
    # Claude 27-11-2026: volver a tocar «Postular» en el MISMO aviso no gasta otra postulación destacada
    if (a.tipo == Aviso.Tipo.PERSONAL and getattr(request.user, "rol", "") == "maquinista"
            and not Contacto.objects.filter(usuario=request.user, aviso_id=a.pk).exists()):
        beneficio = Beneficio.consumir(request.user, Beneficio.Tipo.POSTULACIONES)
    Contacto.objects.create(usuario=request.user, perfil_id=a.perfil_id, aviso_id=a.pk,
                            beneficio=beneficio, destacada=bool(beneficio))
    return _whatsapp(celular, texto_aviso(a))


def texto_aviso(a):
    """Percy 09-12-2026 («revisa los mensajes de respuesta»): el mensaje listo depende de QUÉ es el aviso. Antes todo
    aviso importado decía «Tengo experiencia y estoy disponible. ¿Sigue el puesto?», también los de venta de máquinas."""
    from sitio.templatetags.chambatex import sin_gritos
    sitio = Configuracion.actual().nombre_sitio
    t = sin_gritos(a.titulo or "").strip()
    t = t if len(t) <= 60 else t[:60].rsplit(" ", 1)[0].rstrip(" ,.;-")
    t = t.rstrip("…").strip()
    T = Aviso.Tipo
    if a.tipo == T.PERSONAL:
        cuerpo = f"vi tu aviso «{t}». Tengo experiencia y estoy disponible. ¿Sigue el puesto?"
    elif a.tipo == T.VENTA and a.categoria == Aviso.Categoria.ROPA:
        cuerpo = f"vi que vendes «{t}». ¿Cuál es el precio por mayor y desde cuántas prendas?"
    elif a.tipo == T.VENTA:
        cuerpo = (f"vi que vendes «{t}». ¿Sigue disponible? ¿Cuál es el precio y dónde la puedo ver?"
                  if a.categoria == "maquina" else f"vi que vendes «{t}». ¿Sigue disponible? ¿Qué precio tiene?")
    elif a.tipo == T.COMPRA and a.categoria == Aviso.Categoria.ROPA:
        cuerpo = f"vi que buscas «{t}». Vendo ropa por mayor. ¿Te paso fotos y precios?"
    elif a.tipo == T.COMPRA:
        cuerpo = f"vi que buscas «{t}». Tengo una que te puede servir. ¿Te paso fotos y precio?"
    elif a.tipo == T.SERVICIO:
        cuerpo = f"vi que ofreces «{t}». Quiero cotizar: ¿cuánto cobras y en cuánto tiempo lo entregas?"
    elif a.tipo == T.TRABAJO:
        cuerpo = f"vi que ofreces tu trabajo «{t}». Tengo trabajo en mi taller. ¿Sigues disponible?"
    elif a.tipo == T.TALLER:
        cuerpo = f"vi tu pedido «{t}». Tengo taller y puedo hacerlo. ¿Te paso precio y tiempo de entrega?"
    else:
        cuerpo = f"vi tu anuncio «{t}». Quisiera más información."
    return f"Hola, {cuerpo} (Te encontré en {sitio})"


# --- Pedidos de clientes vistos en grupos (Percy 25-11-2026: «los 3») ---

def _tomar_pedido(request, p):
    """Reserva uno de los MAX_TALLERES cupos del cliente para este usuario. Devuelve un redirect si no puede.
    Percy 25-11-2026 («corrige todo» + council): solo con ficha completa de taller o servicio; Ilimitado abre todos;
    paquete o prueba 3 por semana; sin plan 1. El pedido sin respuesta en 48 h se libera gratis."""
    from avisos import servicios as avisos_srv
    from avisos.models import PedidoContacto, PedidoVisto
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.utils import formats, timezone
    volver = f"/avisos/pedido/{p.pk}/"
    with transaction.atomic():
        # bloquea al usuario (dos pedidos a la vez no gastan dos veces el mismo cupo) y al pedido (máx. 5 talleres)
        # (y a todas las cuentas de este dispositivo, que comparten el cupo: dos clics a la vez no se lo saltan)
        list(get_user_model().objects.select_for_update().filter(
            pk__in=avisos_srv._cuentas_del_dispositivo(request, request.user)).order_by("pk").values_list("pk", flat=True))
        PedidoVisto.objects.select_for_update().get(pk=p.pk)
        if p.contactos.filter(usuario=request.user).exists():  # ya es suyo: volver a abrirlo no gasta nada
            return None
        if not request.user.is_superuser and p.cupos_libres == 0:
            messages.warning(request, f"A este cliente ya le escribieron {PedidoVisto.MAX_TALLERES} talleres. Prueba con otro.")
            return redirect(volver)
        acceso = avisos_srv.acceso_pedidos(request.user, request)
        # con tope semanal (no Ilimitado), escribirle a un cliente que nadie atendió no gasta el cupo ni la oferta
        sin_respuesta = (acceso.motivo in ("", "cupo") and acceso.restantes is not None
                         and avisos_srv.pedido_sin_respuesta(p))
        if not acceso.puede and not sin_respuesta:
            if acceso.motivo == "rol":
                messages.info(request, "Estos clientes buscan taller: solo les escriben talleres y servicios. "
                                       "Para ti hay talleres que buscan personal.")
                return redirect("/avisos/?tipo=personal")
            if acceso.motivo == "ficha":
                messages.info(request, "Completa tu ficha (una foto o una descripción) para escribir a clientes: "
                                       "así el cliente sabe quién le escribe.")
                return redirect("directorio:mi_ficha")
            cuando = (f" Tendrás otro el {formats.date_format(timezone.localtime(acceso.vuelve), 'l j/n').lower()}."
                      if acceso.vuelve else "")
            messages.info(request, f"Ya usaste tus clientes de esta semana.{cuando} Con el plan Ilimitado les escribes "
                                   "a todos ahora y tu ficha sale primero.")
            return redirect("avisos:planes")
        if (not sin_respuesta and not acceso.beneficio and acceso.medios is not None
                and acceso.medios < p.peso_cupo):  # le queda ½ y este cliente tiene WhatsApp (cuenta 1)
            messages.info(request, "Te queda medio cliente esta semana. Este cliente tiene WhatsApp y eso gasta 1. "
                                   "Busca uno con Messenger o comentario (gasta medio) o pasa al plan Ilimitado.")
            return redirect(volver)
        freno = _freno(request, volver)  # solo cuenta cuando de verdad toma un cliente nuevo
        if freno:
            return freno
        beneficio = None
        if acceso.beneficio and not sin_respuesta:  # Claude 29-11: después del freno (antes se gastaba sin contacto)
            beneficio = Beneficio.consumir(request.user, Beneficio.Tipo.CONTACTOS)
            if beneficio is None:
                messages.info(request, "Tus ofertas ya se usaron. Con el plan Ilimitado les escribes a todos ahora.")
                return redirect("avisos:planes")
        PedidoContacto.objects.get_or_create(pedido=p, usuario=request.user,
                                             defaults={"gratis_sin_respuesta": sin_respuesta, "beneficio": beneficio,
                                                       "peso": p.peso_cupo})
    return None


@login_required
@require_POST
def pedido(request, pk):
    """WhatsApp del cliente que buscó taller. Exige cuenta, frena a quien recolecta y lo abren como mucho
    PedidoVisto.MAX_TALLERES talleres distintos (el cliente no recibe 50 mensajes). El número nunca va en el HTML."""
    from avisos.models import PedidoVisto
    p = get_object_or_404(PedidoVisto.recientes(), pk=pk)
    if not p.contactable:
        raise Http404
    corte = _tomar_pedido(request, p)
    if corte:
        return corte
    # sin «te encontré en ChambaTex»: el cliente no publicó aquí, y no se le dice algo que no es
    return _whatsapp(p.whatsapp, p.texto_contacto())


@login_required
@require_POST
def pedido_messenger(request, pk):
    """Percy 02-12-2026: el cliente sin WhatsApp pero con perfil de Facebook: se abre su Messenger con el mensaje
    escrito (el botón además lo copia). Mismas reglas y cupo que el WhatsApp."""
    from avisos.models import PedidoVisto
    p = get_object_or_404(PedidoVisto.recientes(), pk=pk)
    if not p.tiene_facebook:
        raise Http404
    corte = _tomar_pedido(request, p)
    if corte:
        return corte
    m = re.match(r"^https://www\.facebook\.com/(?:profile\.php\?id=)?([A-Za-z0-9.]+)$", p.facebook)
    return redirect(f"https://m.me/{m.group(1)}?text={quote(p.texto_contacto())}")


@login_required
@require_POST
def pedido_publicacion(request, pk):
    """Enlace al post del cliente en su grupo. Mismas reglas que el WhatsApp (antes era gratis y sin tope, y se
    saltaba el máximo de talleres): ver el post también toma uno de los cupos. Solo enlaces de grupos públicos."""
    from avisos.models import PedidoVisto
    from directorio.management.commands.importar_hipertex import ENLACE_OK
    p = get_object_or_404(PedidoVisto.recientes(), pk=pk)
    if not ENLACE_OK.match(p.enlace or ""):
        raise Http404
    corte = _tomar_pedido(request, p)
    if corte:
        return corte
    return redirect(p.enlace)


@login_required
@require_POST
def pedido_invitar(request, pk):
    """Solo el equipo: abre WhatsApp con la invitación a publicar gratis en ChambaTex (la manda una persona, uno por
    uno; nunca en masa) y anota que ya se le invitó."""
    from django.utils import timezone

    from avisos.models import PedidoVisto
    if not request.user.is_staff:
        raise Http404
    p = get_object_or_404(PedidoVisto.recientes(), pk=pk)
    if not p.contactable:
        raise Http404
    if p.invitado:  # no invitar dos veces a la misma persona
        messages.info(request, f"A este cliente ya lo invitaron el {timezone.localtime(p.invitado):%d/%m a las %H:%M}.")
        return redirect(f"/avisos/pedido/{p.pk}/")
    PedidoVisto.objects.filter(pk=p.pk).update(invitado=timezone.now())
    sitio = Configuracion.actual().nombre_sitio
    enlace = request.build_absolute_uri("/avisos/nuevo/?tipo=taller")
    return _whatsapp(p.whatsapp, f"Hola, vimos que buscas taller para {p.prendas}. En {sitio} puedes publicar tu pedido "
                                 f"gratis y te escriben varios talleres para cotizar: {enlace}")
