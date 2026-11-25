"""Contacto por WhatsApp sin poner el celular en el HTML.

El botón apunta a /contactar/...; aquí se exige cuenta, se limita cuántos contactos
abre una persona por día (frena a quien quiere recolectar celulares), se registra
el contacto (estadística para el dueño) y recién entonces se redirige a WhatsApp."""
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect

from avisos.models import Aviso
from sitio.limites import excede_usuario
from sitio.models import Configuracion

from .models import Contacto, Perfil

MAX_POR_DIA = 40


def _whatsapp(celular: str, texto: str):
    return redirect(f"https://wa.me/51{celular}?text={quote(texto)}")


def _freno(request, volver):
    if excede_usuario(request.user, "wa", MAX_POR_DIA, 86400):
        messages.warning(request, "Abriste muchos contactos hoy. Vuelve mañana o escríbenos si es un error.")
        return redirect(volver)
    return None


@login_required
def perfil(request, pk):
    p = get_object_or_404(Perfil.objects.publicos().select_related("dueno"), pk=pk)
    if p.dueno_id == request.user.id:
        return redirect(p)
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
    sobre = " ".join(str(request.GET.get("sobre") or "").split())[:80]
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
def facebook(request, pk):
    """Maquinista de Facebook sin número (Percy 19-11-2026): abre su perfil para mandarle un mensaje.
    Igual que WhatsApp: pide cuenta, frena a quien recolecta y registra el contacto."""
    p = get_object_or_404(Perfil.objects.publicos(), pk=pk)
    if not p.tiene_facebook:  # valida el enlace (nunca redirige a otra web) y que no tenga dueño
        raise Http404
    freno = _freno(request, p.get_absolute_url())
    if freno:
        return freno
    Contacto.objects.create(usuario=request.user, perfil=p)
    return redirect(p.facebook_perfil)


@login_required
def aviso(request, pk):
    a = get_object_or_404(Aviso.vigentes().select_related("autor", "perfil__dueno"), pk=pk)
    if a.autor_id and a.autor_id == request.user.id:
        return redirect("/avisos/?mios=1")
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
    Contacto.objects.create(usuario=request.user, perfil_id=a.perfil_id, aviso_id=a.pk)
    sitio = Configuracion.actual().nombre_sitio
    if a.autor_id:
        texto = f"Hola, vi tu aviso «{a.titulo}» en {sitio}."
        if a.tipo == Aviso.Tipo.PERSONAL:
            texto = (f"Hola, vi tu aviso de {a.titulo.lower()} en {sitio}. "
                     "Tengo experiencia y estoy disponible. ¿Sigue el puesto?")
        return _whatsapp(celular, texto)
    return _whatsapp(celular, f"Hola, vi tu anuncio «{a.titulo}». Tengo experiencia y estoy disponible. "
                              f"¿Sigue el puesto? (Te encontré en {sitio})")
