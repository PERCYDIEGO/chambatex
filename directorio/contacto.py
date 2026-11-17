"""Contacto por WhatsApp sin poner el celular en el HTML.

El botón apunta a /contactar/...; aquí se exige cuenta, se limita cuántos contactos
abre una persona por día (frena a quien quiere recolectar celulares), se registra
el contacto (estadística para el dueño) y recién entonces se redirige a WhatsApp."""
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect

from avisos.models import Aviso
from sitio.limites import excede
from sitio.models import Configuracion

from .models import Contacto, Perfil

MAX_POR_DIA = 40


def _whatsapp(celular: str, texto: str):
    return redirect(f"https://wa.me/51{celular}?text={quote(texto)}")


def _freno(request, volver):
    if excede(f"wa:{request.user.id}", MAX_POR_DIA, 86400):
        messages.warning(request, "Abriste muchos contactos hoy. Vuelve mañana o escríbenos si es un error.")
        return redirect(volver)
    return None


@login_required
def perfil(request, pk):
    p = get_object_or_404(Perfil.objects.publicos().select_related("dueno"), pk=pk, dueno__isnull=False)
    if p.dueno_id == request.user.id:
        return redirect(p)
    freno = _freno(request, p.get_absolute_url())
    if freno:
        return freno
    Contacto.objects.create(usuario=request.user, perfil=p)
    sitio = Configuracion.actual().nombre_sitio
    texto = (f"Hola {p.nombre}, vi tu ficha en {sitio}. " +
             ("Tengo trabajo para ti." if p.tipo == "maquinista" else "Quiero cotizar."))
    return _whatsapp(p.dueno.celular, texto)


@login_required
def aviso(request, pk):
    a = get_object_or_404(Aviso.vigentes().select_related("autor"), pk=pk)
    if a.autor_id == request.user.id:
        return redirect("/avisos/?mios=1")
    freno = _freno(request, "/avisos/")
    if freno:
        return freno
    Contacto.objects.create(usuario=request.user, perfil_id=a.perfil_id, aviso_id=a.pk)
    return _whatsapp(a.autor.celular, f"Hola, vi tu aviso «{a.titulo}» en {Configuracion.actual().nombre_sitio}.")
