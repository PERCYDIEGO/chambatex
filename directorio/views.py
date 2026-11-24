import math

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.cache import cache
from django.http import Http404, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from resenas.models import Resena
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede, ip

from avisos import servicios as avisos_srv

from . import estadisticas, servicios
from .busqueda import ORDENES, Busqueda
from .forms import PerfilForm, ReclamoForm
from .models import RUTA_TIPO, TIPO_RUTA, FotoPerfil, Perfil, Tipo
from .vistas import sumar_vista

POR_PAGINA = 24
TITULOS = {
    Tipo.TALLER: "Talleres",
    Tipo.MAQUINISTA: "Maquinistas",
    Tipo.PROVEEDOR: "Servicios",
    Tipo.TIENDA: "Máquinas, telas e insumos",
}


def explorar(request, ruta="talleres"):
    tipo = TIPO_RUTA.get(ruta)
    if not tipo:
        raise Http404
    b = Busqueda(tipo, request.GET)
    if request.GET.get("conteo"):  # el panel de filtros pide el número en vivo
        if excede(f"conteo:{ip(request)}", 120, 60):
            return JsonResponse({"n": None}, status=429)
        return JsonResponse({"n": b.contar()})
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo=TITULOS[tipo], total=b.contar(), por_pagina=POR_PAGINA, que=TITULOS[tipo].lower())
    pagina = Paginator(b.resultados(), POR_PAGINA).get_page(request.GET.get("pagina"))
    grupos = b.grupos()
    return render(request, "directorio/explorar.html", {
        "tipo": tipo, "ruta": ruta, "titulo": TITULOS[tipo], "pagina": pagina, "busqueda": b, "grupos": grupos,
        "chips": b.chips(grupos), "ordenes": ORDENES,
        "pestanas": cache.get_or_set("pestanas:v2", lambda: [(RUTA_TIPO[t], TITULOS[t], Busqueda(t, QueryDict()).contar())
                                                              for t in Tipo.values], 300),
    })


def ficha(request, ruta, slug):
    perfil = get_object_or_404(Perfil.objects.publicos().select_related("zona", "especialidad", "dueno")
                               .prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo", "busca_personal"),
                               slug=slug, tipo=TIPO_RUTA.get(ruta))
    sumar_vista(request, perfil.pk)
    resenas = (Resena.objects.publicadas().filter(perfil=perfil).select_related("autor").order_by("-creado"))
    pagina = Paginator(resenas, 12).get_page(request.GET.get("pagina"))
    mia = request.user.is_authenticated and Resena.objects.filter(perfil=perfil, autor=request.user).first()
    return render(request, "directorio/ficha.html", {
        "perfil": perfil, "resenas": pagina, "mi_resena": mia, "reparto": reparto_estrellas(resenas),
        "es_dueno": request.user.is_authenticated and perfil.dueno_id == request.user.id,
        "reclamo_pendiente": request.user.is_authenticated and perfil.reclamos.filter(usuario=request.user, estado="pendiente").exists(),
    })


def reparto_estrellas(resenas):
    """Cuántas reseñas hay de 5, 4, 3, 2 y 1 estrellas (como las barras de Airbnb)."""
    cuenta = {n: 0 for n in range(1, 6)}
    for fila in resenas.values_list("p1", "p2", "p3", "p4"):
        cuenta[min(5, max(1, int(sum(fila) / 4)))] += 1  # 4.75 cuenta en 4: no infla las barras
    total = sum(cuenta.values()) or 1
    return [{"estrellas": n, "cantidad": cuenta[n], "pct": round(cuenta[n] * 100 / total)} for n in range(5, 0, -1)]


@login_required
def reclamar(request, ruta, slug):
    perfil = get_object_or_404(Perfil.objects.publicos(), slug=slug, tipo=TIPO_RUTA.get(ruta))
    if perfil.reclamado:
        messages.info(request, "Esta ficha ya tiene dueño.")
        return redirect(perfil)
    form = ReclamoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        reclamo = servicios.reclamar(perfil, request.user, form.cleaned_data.get("prueba"), form.cleaned_data.get("mensaje") or "")
        if reclamo.estado == "aprobado":
            messages.success(request, "Tu celular coincide con el de los anuncios: la ficha ya es tuya. Completa tus datos.")
            return redirect("directorio:mi_ficha")
        messages.success(request, "Recibimos tu solicitud. La revisamos y te avisamos por WhatsApp.")
        return redirect(perfil)
    return render(request, "directorio/reclamar.html", {"perfil": perfil, "form": form})


@login_required
def mi_ficha(request):
    usuario = request.user
    if not usuario.tiene_ficha_propia:
        messages.info(request, "Si buscas quién te confeccione no necesitas ficha: publica un aviso «Busco taller» o pide precios en Comunidad.")
        return redirect("avisos:lista")
    perfil = usuario.perfiles.first()
    tipo = perfil.tipo if perfil else usuario.rol
    form = PerfilForm(request.POST or None, request.FILES or None, instance=perfil, tipo=tipo,
                      initial=None if perfil else {"nombre": usuario.nombre})
    avatar_viejo = perfil.avatar.name if perfil and perfil.avatar else ""
    if request.method == "POST" and form.is_valid():
        nuevo = form.save(commit=False)
        nuevo.tipo, nuevo.dueno, nuevo.verificado = tipo, usuario, usuario.celular_verificado
        nuevo.save()
        form.save_m2m()
        if avatar_viejo and avatar_viejo != (nuevo.avatar.name or ""):
            nuevo.avatar.storage.delete(avatar_viejo)  # «Quitar foto» o foto nueva: la anterior deja de estar en línea
        fotos = request.FILES.getlist("fotos")[: max(0, 6 - nuevo.fotos.count())]
        errores = 0
        for i, f in enumerate(fotos):
            try:
                FotoPerfil.objects.create(perfil=nuevo, imagen=f, orden=nuevo.fotos.count() + i)
            except Exception:
                errores += 1
        if errores:
            messages.warning(request, f"{errores} foto(s) no se pudieron leer. Sube JPG, PNG o WEBP.")
        sus = avisos_srv.iniciar_prueba(nuevo)
        if sus:  # embudo: la ficha quedó completa → prueba gratis del plan completo
            dias = (sus.vence - sus.creado).days
            messages.success(request, f"Tu ficha está completa. Te regalamos {dias} días del plan {sus.plan.nombre}: "
                                      "sales primero en las búsquedas y ves cuántos te visitan y te escriben cada día. Míralo en «Mi ficha».")
        else:
            messages.success(request, "Tu ficha quedó guardada y ya se ve en el directorio.")
        return redirect(nuevo)
    if perfil:
        avisos_srv.iniciar_prueba(perfil)  # fichas que ya estaban completas antes de existir la prueba
    return render(request, "directorio/mi_ficha.html", {"form": form, "perfil": perfil, "tipo": tipo,
                                                         **(_panel(usuario, perfil) if perfil else {})})


def _panel(usuario, perfil) -> dict:
    """Números de la ficha y estado del plan para Mi ficha (embudo, docs/PLAN_EMBUDO.md)."""
    from django.utils import timezone
    from sitio.models import Configuracion
    ahora = timezone.now()
    p = avisos_srv.prueba(usuario)
    con_detalle = avisos_srv.tiene_estadisticas(usuario)
    ctx = {"numeros": estadisticas.resumen(perfil), "con_detalle": con_detalle,
           "detalle": estadisticas.detalle(perfil) if con_detalle else None,
           "plan_pagado": avisos_srv.plan_pagado_vigente(usuario)}
    if p and p.vence and p.vence > ahora:
        ctx["prueba_activa"], ctx["prueba_dias"] = p, math.ceil((p.vence - ahora).total_seconds() / 86400)
    elif p and not ctx["plan_pagado"]:
        ctx["prueba_fin"], ctx["prueba_numeros"] = p, estadisticas.en_periodo(perfil, p.creado, p.vence)
    elif not p and not perfil.prueba_usada and not ctx["plan_pagado"] and Configuracion.actual().dias_prueba:
        ctx["prueba_disponible"] = Configuracion.actual().dias_prueba  # completa tu ficha y la recibes
    return ctx


@login_required
@require_POST
def borrar_foto(request, pk):
    foto = get_object_or_404(FotoPerfil, pk=pk, perfil__dueno=request.user)
    foto.imagen.delete(save=False)
    foto.delete()
    messages.success(request, "Foto quitada.")
    return redirect("directorio:mi_ficha")
