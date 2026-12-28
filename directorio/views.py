import math

from urllib.parse import quote
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.cache import cache
from django.http import Http404, JsonResponse, QueryDict
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_POST

from cuentas.models import Usuario
from resenas.models import Resena
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede, ip

from avisos import servicios as avisos_srv
from avisos import views as avisos_views
from avisos.models import Aviso, PedidoVisto

from . import estadisticas, servicios
from .busqueda import ORDENES, Busqueda
from .forms import MaquinaFormSet, PerfilForm, ReclamoForm, TipoFichaForm
from .models import RUTA_TIPO, TIPO_RUTA, FotoPerfil, Perfil, Tipo
from .vistas import sumar_vista

MAX_FOTOS_FICHA = 24  # Percy 07-12-2026: entra un grupo de muestras además del local, máquinas y trabajos
from sitio.templatetags.chambatex import precio_venta, producto_venta

POR_PAGINA = 24
TITULOS = {
    Tipo.TALLER: "Talleres",
    Tipo.MAQUINISTA: "Personal",  # Percy 25-11-2026: maquinistas, muestristas, cortadores… (la ruta sigue /maquinistas/)
    Tipo.PROVEEDOR: "Servicios",
    Tipo.TIENDA: "Telas e insumos",  # Percy 27-11-2026: las máquinas tienen su propia sección (/maquinas/)
}


def pestanas():
    """Pestañas de Buscar, con Máquinas antes de Telas e insumos (Percy 27-11-2026)."""
    def armar():
        from .maquinas import items_talleres, items_venta
        filas = [(RUTA_TIPO[t], TITULOS[t], contar_pestana(t)) for t in Tipo.values]
        # Percy 07-12-2026: Máquinas = máquinas de talleres registrados (las ventas están en Avisos)
        filas.insert(len(filas) - 1, ("maquinas", "Máquinas", len(items_talleres())))
        filas.insert(len(filas) - 1, ("insumos", "Insumos", len(items_venta("insumo"))))
        return filas
    return cache.get_or_set("pestanas:v8", armar, 300)


def explorar(request, ruta="talleres"):
    tipo = TIPO_RUTA.get(ruta)
    if not tipo:
        raise Http404
    b = Busqueda(tipo, request.GET)
    if request.GET.get("conteo"):  # el panel de filtros pide el número en vivo
        if excede(f"conteo:{ip(request)}", 120, 60):
            return JsonResponse({"n": None}, status=429)
        return JsonResponse({"n": len(productos_tienda(b)) if tipo == Tipo.TIENDA else b.contar()})
    productos = tipo == Tipo.TIENDA
    if productos:  # Percy 24-11-2026: en Tiendas cada publicación en venta es su propia card (son máquinas distintas)
        lista = productos_tienda(b)
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo=TITULOS[tipo], total=len(lista) if productos else b.contar(),
                     por_pagina=POR_PAGINA, que=TITULOS[tipo].lower())
    pagina = Paginator(lista if productos else b.resultados(), POR_PAGINA).get_page(request.GET.get("pagina"))
    if b.q and pagina.paginator.count:
        request.paso_producto = "busqueda_util"
    if productos:
        pagina.object_list = armar_productos(pagina.object_list)
    else:
        pagina.object_list = list(pagina.object_list)
        _poner_aviso_ahora(pagina.object_list)
    grupos = b.grupos()
    chips, frecuentes = b.chips(grupos), b.frecuentes(grupos, request.GET)
    # Claude 29-11-2026 (council UI): un filtro activo que ya sale como pastilla rápida con su × no se repite en «Filtros activos»
    en_pastilla = {(f["clave"], f["valor"]) for f in frecuentes if f.get("activa")}
    return render(request, "directorio/explorar.html", {
        "tipo": tipo, "ruta": ruta, "titulo": TITULOS[tipo], "pagina": pagina, "busqueda": b, "grupos": grupos,
        "chips": chips, "chips_sueltos": [c for c in chips if (c["clave"], c["valor"]) not in en_pastilla],
        "frecuentes": frecuentes, "ordenes": ORDENES,
        "pestanas": pestanas(),
        "clientes_n": cache.get_or_set("pestana:clientes", contar_clientes, 300),
        "pedidos_n": PedidoVisto.resumen()["total"],  # pedidos vistos en grupos: también salen en «Clientes»
        **(avisos_views.contexto_pedidos(request, "banner") if tipo == Tipo.TALLER else {}),
    })


def contar_clientes():
    """Percy 25-11-2026: pestaña «Clientes» = avisos «Busca taller» vigentes publicados con cuenta de ChambaTex.
    Los leads de clientes de Hipertex NO se importan (son de Hipertex)."""
    return Aviso.vigentes().filter(tipo=Aviso.Tipo.TALLER, autor__isnull=False).count()


def contar_pestana(t):
    """Tiendas cuenta publicaciones en venta (council UX 24-11-2026: el mismo número en pestaña, barra y botón)."""
    b = Busqueda(t, QueryDict())
    return len(productos_tienda(b)) if t == Tipo.TIENDA else b.contar()


def productos_tienda(b):
    """Lista liviana (pk, n.º de anuncio) para paginar: un renglón por publicación en venta de cada tienda importada.
    La tienda con dueño (o sin anuncios) sale una vez, como ficha. Con búsqueda, de una tienda solo salen las
    publicaciones que la mencionan (si ninguna lo hace, coincidió por rubro o zona: salen todas).
    Council UX 24-11-2026: se intercalan por vendedor (1.ª de cada tienda, luego la 2.ª…) para que uno solo no llene
    la pantalla; el orden de las tiendas (destacada, con WhatsApp, reciente…) se respeta en cada vuelta.
    Cada renglón: (pk, n.º de anuncio, cuántas tiene en venta)."""
    import unicodedata

    def plano(t):
        return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    from .maquinas import clasificar
    palabras = [p for p in plano(b.q).split() if len(p) >= 3]
    from .maquinas import es_repetido, mismo_vendedor_repite
    tiendas, datos = [], {}
    vistos = set()  # Percy 27-11-2026: un anuncio = una tarjeta (misma foto, enlace o texto), también entre fichas
    for pk, dueno, enlaces in b.resultados().values_list("pk", "dueno_id", "enlaces"):
        idx = [i for i, e in enumerate(enlaces or []) if e.get("texto") or e.get("img")] if not dueno else []
        if b.tipo == Tipo.TIENDA:  # Percy 27-11-2026: en Telas e insumos no salen las máquinas (tienen su sección)
            idx = [i for i in idx if not _es_maquina(clasificar(enlaces[i].get("texto")))]
        if palabras:
            con = [i for i in idx if any(p in plano(enlaces[i].get("texto")) for p in palabras)]
            idx = con or idx
        # council UI 24-11-2026: la misma publicación copiada dos veces sale una sola vez
        previos = []
        unicos = [i for i in idx if not es_repetido(enlaces[i], vistos)
                  and not (enlaces[i].get("texto") and mismo_vendedor_repite(enlaces[i]["texto"], previos))]
        datos.update({(pk, i): bool(producto_venta(enlaces[i].get("texto")) or precio_venta(enlaces[i].get("texto")))
                      for i in unicos})
        tiendas.append([(pk, i, len(unicos)) for i in unicos] or [(pk, None, 0)])
    lista, vuelta = [], 0
    while True:
        fila = [t[vuelta] for t in tiendas if vuelta < len(t)]
        if not fila:  # sin nombre ni precio no dice nada: van al final (council UI)
            return sorted(lista, key=lambda r: r[1] is not None and not datos.get((r[0], r[1])))
        lista.extend(fila)
        vuelta += 1


def _poner_aviso_ahora(perfiles):
    """Percy 07-12-2026: en la tarjeta del Directorio, lo que la ficha busca ahora (su aviso vigente más nuevo,
    que no sea «busca personal»: ese ya sale como «Busca: …»). Una sola consulta para toda la página."""
    from django.db.models import Q
    from avisos.models import Aviso
    duenos = {p.dueno_id: p for p in perfiles if p.dueno_id}
    por_pk = {p.pk: p for p in perfiles if p.dueno_id}
    if not duenos:
        return
    for a in (Aviso.vigentes().filter(Q(autor_id__in=duenos) | Q(perfil__in=list(duenos.values())))
              .exclude(tipo=Aviso.Tipo.PERSONAL).order_by("-creado").only("pk", "titulo", "tipo", "autor_id", "perfil_id", "creado")):
        p = por_pk.get(a.perfil_id) if a.perfil_id else duenos.get(a.autor_id)  # QA: con 2 fichas, cada aviso a la suya
        if p is not None and not hasattr(p, "aviso_ahora"):
            p.aviso_ahora = a


def _es_maquina(c):
    """Publicación que va en /maquinas/ (o es alguien que busca comprar, o de otro país): no sale en Telas e insumos."""
    return c["maquina"] or c["compra"] or c["extranjero"]


def armar_productos(filas):
    """De (pk, n.º) a {perfil, e (anuncio para la vista), n}: trae solo las fichas de esta página."""
    pks = {pk for pk, _, _ in filas}
    perfiles = {p.pk: p for p in Perfil.objects.filter(pk__in=pks).select_related("zona", "dueno")
                .prefetch_related("rubros", "fotos")}
    salida = []
    for pk, i, total in filas:
        p = perfiles.get(pk)
        if p is None:
            continue
        vista = p.enlaces_vista
        salida.append({"perfil": p, "e": vista[i] if i is not None and i < len(vista) else None, "n": i, "total": total})
    return salida


def ficha(request, ruta, slug):
    from .models import SlugAnterior
    if not Perfil.objects.filter(slug=slug).exists():
        viejo = SlugAnterior.objects.select_related("perfil").filter(slug=slug).first()
        if viejo and viejo.perfil.activo:
            return redirect(viejo.perfil.get_absolute_url(), permanent=True)
    perfil = get_object_or_404(Perfil.objects.publicos().select_related("zona", "especialidad", "dueno")
                               .prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo", "busca_personal", "otros_oficios"),
                               slug=slug, tipo=TIPO_RUTA.get(ruta))
    sumar_vista(request, perfil.pk)
    resenas = (Resena.objects.publicadas().filter(perfil=perfil).select_related("autor").order_by("-creado"))
    pagina = Paginator(resenas, 12).get_page(request.GET.get("pagina"))
    mia = request.user.is_authenticated and Resena.objects.filter(perfil=perfil, autor=request.user).first()
    mi_perfil = request.user.perfiles.order_by("pk").first() if request.user.is_authenticated else None
    numeros_reclamo, frases_reclamo = {}, []
    if not perfil.reclamado:  # Percy 03-12-2026: «¿Es tu taller?» con lo que ya pasó con su ficha
        from . import gancho
        numeros_reclamo = gancho.numeros(perfil)
        # council (Ley 29733): cuántos tocaron su WhatsApp solo lo ve quien llega desde la invitación o el equipo
        frases_reclamo = gancho.frases(numeros_reclamo, con_toques=bool(request.GET.get("reclamar")) or request.user.is_staff)
    return render(request, "directorio/ficha.html", {
        "numeros_reclamo": numeros_reclamo, "frases_reclamo": frases_reclamo,
        "perfil": perfil, "resenas": pagina, "mi_resena": mia, "reparto": reparto_estrellas(resenas),
        "es_dueno": request.user.is_authenticated and perfil.dueno_id == request.user.id,
        "reclamo_pendiente": request.user.is_authenticated and perfil.reclamos.filter(usuario=request.user, estado="pendiente").exists(),
        "mi_ficha": mi_perfil if mi_perfil and mi_perfil.activo else None,
        "mi_ficha_pausada": mi_perfil if mi_perfil and not mi_perfil.activo else None,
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
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para reclamar esta ficha.")
    form = ReclamoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        reclamo = servicios.reclamar(perfil, request.user, form.cleaned_data.get("prueba"), form.cleaned_data.get("mensaje") or "")
        if reclamo.estado == "aprobado":
            messages.success(request, "Tu celular coincide con el de los anuncios: la ficha ya es tuya. Completa tus datos.")
            return redirect("directorio:mi_ficha")
        messages.success(request, "Recibimos tu solicitud. La revisamos y te avisamos por WhatsApp.")
        return redirect(perfil)
    return render(request, "directorio/reclamar.html", {"perfil": perfil, "form": form})


TIPOS_CON_FICHA = (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR, Tipo.TIENDA)


def _tipo_de_ficha(usuario, perfil):
    if perfil and perfil.activo and perfil.tipo in TIPOS_CON_FICHA:
        return perfil.tipo
    if usuario.tiene_ficha_propia and usuario.rol in TIPOS_CON_FICHA:
        return usuario.rol
    return "no"


@login_required
def mi_ficha(request):
    usuario = request.user
    perfil = usuario.perfiles.first()
    tipo = _tipo_de_ficha(usuario, perfil)
    tipo_form = TipoFichaForm(request.POST or None, actual=tipo)
    cambio_tipo = request.method == "POST" and "tipo_ficha" in request.POST

    if cambio_tipo and tipo_form.is_valid():
        elegido = tipo_form.cleaned_data["tipo"]
        if elegido == "no":
            if perfil:
                Perfil.objects.filter(pk=perfil.pk).update(activo=False)
            if usuario.rol not in Usuario.ROLES_SIN_FICHA:  # una «marca» sigue siendo marca
                Usuario.objects.filter(pk=usuario.pk).update(rol=Usuario.Rol.CLIENTE)
            messages.info(request, "Listo: quedaste como cliente, sin ficha. Puedes publicar lo que necesitas y buscar talleres.")
            return redirect("avisos:lista")
        if perfil:
            Perfil.objects.filter(pk=perfil.pk).update(tipo=elegido, activo=True)
            perfil.refresh_from_db()
        else:
            perfil = Perfil.objects.create(tipo=elegido, nombre=usuario.nombre, dueno=usuario,
                                           verificado=usuario.celular_verificado)
        if usuario.rol != elegido:
            Usuario.objects.filter(pk=usuario.pk).update(rol=elegido)
        messages.success(request, f"Listo: tu ficha ahora es de {dict(Tipo.choices)[elegido].lower()}. Revisa sus datos abajo.")
        return redirect("directorio:mi_ficha")

    if tipo == "no":
        form = None
        maquinas = None
    else:
        datos = None if cambio_tipo else (request.POST or None)
        archivos = None if cambio_tipo else (request.FILES or None)
        form = PerfilForm(datos, archivos, instance=perfil, tipo=tipo,
                          initial=None if perfil else {"nombre": usuario.nombre})
        maquinas = (MaquinaFormSet(datos, archivos, instance=perfil, prefix="maquinas")
                    if tipo in (Tipo.TALLER, Tipo.TIENDA, Tipo.PROVEEDOR) else None)
    avatar_viejo = perfil.avatar.name if perfil and perfil.avatar else ""
    if form and not cambio_tipo and request.method == "POST" and form.is_valid() and (maquinas is None or maquinas.is_valid()):
        nombre_antes = perfil.nombre if perfil else None
        nuevo = form.save(commit=False)
        nuevo.tipo, nuevo.dueno, nuevo.verificado = tipo, usuario, usuario.celular_verificado
        nuevo.save()
        form.save_m2m()
        if maquinas is not None:
            maquinas.instance = nuevo
            maquinas.save()
        if nombre_antes is not None and nombre_antes != nuevo.nombre and nuevo.renombrar_direccion():
            messages.info(request, "Como cambiaste el nombre, tu ficha tiene una dirección nueva. Los enlaces antiguos siguen funcionando.")
        if avatar_viejo and avatar_viejo != (nuevo.avatar.name or ""):
            nuevo.avatar.storage.delete(avatar_viejo)  # «Quitar foto» o foto nueva: la anterior deja de estar en línea
        # Percy 07-12-2026: fotos por tipo de ficha (local, máquinas, trabajos; maquinista: trabajando y muestras)
        base = nuevo.fotos.count()
        errores, libres = 0, max(0, MAX_FOTOS_FICHA - base)
        subidas = [(FotoPerfil.Tipo.TRABAJOS, f) for f in request.FILES.getlist("fotos")]
        claves = [c for c, _, _ in nuevo.galerias_tipo()]
        if tipo == Tipo.MAQUINISTA and FotoPerfil.Tipo.MUESTRAS not in claves:
            claves.append(FotoPerfil.Tipo.MUESTRAS)  # cualquier oficio puede mostrar muestras
        for clave in claves:
            tope = 8 if clave == FotoPerfil.Tipo.MUESTRAS else 4
            subidas += [(clave, f) for f in request.FILES.getlist(f"fotos_{clave}")[:tope]]
        if len(subidas) > libres:
            messages.warning(request, f"Solo entran {MAX_FOTOS_FICHA} fotos: {len(subidas) - libres} no se subieron. Quita alguna para poner otras.")
        for i, (clave, f) in enumerate(subidas[:libres]):
            try:
                FotoPerfil.objects.create(perfil=nuevo, imagen=f, tipo=clave, orden=base + i)
            except Exception:
                errores += 1
        if errores:
            messages.warning(request, f"{errores} foto(s) no se pudieron leer. Sube JPG, PNG o WEBP.")
        sus = avisos_srv.iniciar_prueba(nuevo, request)
        if sus:
            dias = (sus.vence - sus.creado).days
            messages.success(request, f"Tu ficha está completa. Te regalamos {dias} días del plan {sus.plan.nombre}: "
                                      "sales primero en las búsquedas y ves cuántos te visitan y te escriben cada día. Míralo en «Mi ficha».")
        else:
            messages.success(request, "Tu ficha quedó guardada y ya se ve en el directorio.")
        return redirect(nuevo)
    if form and perfil:
        avisos_srv.iniciar_prueba(perfil, request)
    return render(request, "directorio/mi_ficha.html",
                  {"form": form, "perfil": perfil if form else None, "tipo": tipo, "tipo_form": tipo_form,
                   "maquinas": maquinas, **(_panel(usuario, perfil) if form and perfil else {})})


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


MAQ_POR_PAGINA = 24


def maquinas(request):
    """Percy 27-11-2026: sección Máquinas aparte de Telas e insumos. Cada máquina es su tarjeta, con filtros por tipo
    (recta mecánica, electrónica, automática…), marca, estado, precio, zona y quién vende. «Buscan comprar» en otra vista."""
    from .maquinas import ORDENES as ORDENES_MAQ, FiltroMaquinas, items_talleres
    # Percy 07-12-2026: aquí solo las máquinas de los talleres registrados; las ventas y «buscan comprar» van en Avisos
    if request.GET.get("ver") in ("venta", "compra"):
        return redirect(f"/avisos/?tipo={request.GET['ver']}&categoria=maquina")
    ver = "talleres"
    items = items_talleres()
    # Percy 09-12-2026 (council UX): si ningún taller registró máquinas, no abrir en una pestaña vacía: ir a las en venta
    if not items and not (set(request.GET) - {"q"}):  # con filtros, conteo o llegada de un video se queda
        q = request.GET.get("q", "").strip()
        return redirect("/avisos/?tipo=venta&categoria=maquina" + (f"&q={quote(q)}" if q else ""))
    f = FiltroMaquinas(request.GET, items)
    if request.GET.get("conteo"):  # el panel de filtros pide el número en vivo
        if excede(f"conteo:{ip(request)}", 120, 60):
            return JsonResponse({"n": None}, status=429)
        return JsonResponse({"n": len(f.resultados)})
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis, como en Talleres
        return corte(request, titulo="Máquinas", total=len(f.resultados), por_pagina=MAQ_POR_PAGINA, que="máquinas")
    pagina = Paginator(f.resultados, MAQ_POR_PAGINA).get_page(request.GET.get("pagina"))
    grupos = f.grupos()
    # Claude 28-11-2026: mosaicos de tipo + subtipos de un toque, sugerencias del buscador y «actualizado el …»
    return render(request, "directorio/maquinas.html", {
        "ver": ver, "pagina": pagina, "f": f, "grupos": grupos, "chips": (chips := f.chips(grupos)),
        "chips_visibles": [c for c in chips if c["clave"] != "tipo"],
        "mosaicos": f.tipos_mosaico(), "subtipos": f.subtipos(), "sugerencias": f.sugerencias(),
        "ordenes": ORDENES_MAQ, "pestanas": pestanas(), "ruta": "maquinas",
        "n_venta": Aviso.vigentes().filter(tipo=Aviso.Tipo.VENTA, categoria="maquina").count(),
        "n_compra": Aviso.vigentes().filter(tipo=Aviso.Tipo.COMPRA, categoria="maquina").count(),
        "actualizado": (act := ultima_actualizacion(items, solo_items=True)), "actualizado_txt": texto_cuando(act),
        "clientes_n": cache.get_or_set("pestana:clientes", contar_clientes, 300), "pedidos_n": PedidoVisto.resumen()["total"],
    })


INS_POR_PAGINA = 24


def insumos(request):
    """Percy 27-11-2026: sección Telas e insumos (telas, hilos, avíos, cierres, botones, etiquetas). Cada insumo
    es su propia tarjeta, con filtros por rubro, estado, zona y precio. «Buscan comprar» en otra vista."""
    from .maquinas import ORDENES, FiltroInsumos, items_compra, items_venta
    ver = "compra" if request.GET.get("ver") == "compra" else "venta"
    items = items_compra("insumo") if ver == "compra" else items_venta("insumo")
    f = FiltroInsumos(request.GET, items)
    if request.GET.get("conteo"):  # el panel de filtros pide el número en vivo
        if excede(f"conteo:{ip(request)}", 120, 60):
            return JsonResponse({"n": None}, status=429)
        return JsonResponse({"n": len(f.resultados)})
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis, como en Talleres
        return corte(request, titulo="Telas e insumos", total=len(f.resultados), por_pagina=INS_POR_PAGINA, que="insumos")
    pagina = Paginator(f.resultados, INS_POR_PAGINA).get_page(request.GET.get("pagina"))
    grupos = f.grupos()
    return render(request, "directorio/insumos.html", {
        "ver": ver, "pagina": pagina, "f": f, "grupos": grupos, "chips": (chips := f.chips(grupos)),
        "chips_visibles": [c for c in chips if c["clave"] != "rubro"],
        "mosaicos": f.rubros_mosaico(), "sugerencias": f.sugerencias(),
        "ordenes": ORDENES, "pestanas": pestanas(), "ruta": "insumos",
        "n_venta": len(items) if ver == "venta" else len(items_venta("insumo")),
        "n_compra": len(items) if ver == "compra" else len(items_compra("insumo")),
        "actualizado": (act := ultima_actualizacion(items, solo_items=True)), "actualizado_txt": texto_cuando(act),
        "clientes_n": cache.get_or_set("pestana:clientes", contar_clientes, 300), "pedidos_n": PedidoVisto.resumen()["total"],
    })


def ultima_actualizacion(items=(), solo_items=False):
    """Percy 28-11-2026: «en la cabecera indica la fecha y hora en que se actualizaron los leads». Es el fin de la
    última carga correcta desde la PC (sitio.Actualizacion); si no hay registro, el anuncio más nuevo de la lista.
    `solo_items=True` para MÁQUINAS: ahora solo mostramos publicaciones de cuentas registradas, no la carga de leads."""
    if solo_items:
        fechas = [i.fecha for i in items if i.fecha]
        return max(fechas) if fechas else None
    from sitio.models import Actualizacion

    def calcular():
        act = (Actualizacion.objects.filter(estado=Actualizacion.Estado.OK, fin__isnull=False)
               .order_by("-fin").values_list("fin", flat=True).first())
        return act or ""
    fin = cache.get_or_set("leads:actualizado", calcular, 120)
    if not fin:
        fechas = [i.fecha for i in items if i.fecha]
        fin = max(fechas) if fechas else None
    return fin or None


def texto_cuando(momento):
    """«hoy a las 8:30 a. m.», «ayer a la 1:05 p. m.», «el 26 nov a las 9:00 p. m.» (hora de Lima)."""
    if not momento:
        return ""
    from django.utils import timezone as tz
    loc = tz.localtime(momento) if tz.is_aware(momento) else momento
    h = loc.hour % 12 or 12
    hora = f"{'la' if h == 1 else 'las'} {h}:{loc.minute:02d} {'a. m.' if loc.hour < 12 else 'p. m.'}"
    dias = (tz.localdate() - loc.date()).days
    meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
    dia = "hoy" if dias == 0 else "ayer" if dias == 1 else f"el {loc.day} {meses[loc.month - 1]}"
    return f"{dia} a {hora}"


def maquina_detalle(request, slug):
    """Claude 28-11-2026: cada máquina importada tiene su página (foto grande, anuncio completo y la mejor forma de
    escribirle). Antes la tarjeta llevaba a la ficha del vendedor y muchas decían «Aún sin número» sin otra salida."""
    from .maquinas import buscar_item, items_compra, items_venta
    item, ver = buscar_item(slug)
    if item is None:
        pk = slug.split("-", 1)[0]
        p = Perfil.objects.publicos().filter(pk=pk).first() if pk.isdigit() else None
        if p:  # el anuncio ya no está (vendido o venció): a la ficha del vendedor, que tiene lo demás
            messages.info(request, "Ese anuncio ya no está publicado. Estas son las otras máquinas de este vendedor.")
            return redirect(p)
        raise Http404
    lista = items_venta("maquina") if ver == "venta" else items_compra("maquina")
    raiz = {next((s for s in item.tipos if s != "repuestos-y-motores"), item.tipos[0])} if item.tipos else set()
    del_vendedor = [i for i in lista if i.perfil is not None and item.perfil is not None and i.perfil.pk == item.perfil.pk
                    and i.url != item.url][:4]
    parecidas = [i for i in lista if raiz and set(i.tipos) & raiz and i.url != item.url and i not in del_vendedor]
    parecidas.sort(key=lambda i: (not i.foto, i.zona_slug != item.zona_slug, -(i.fecha.timestamp() if i.fecha else 0)))
    return render(request, "directorio/maquina_detalle.html", {
        "item": item, "ver": ver, "del_vendedor": del_vendedor, "parecidas": parecidas[:4],
        "tipo_slug": item.tipos[0] if item.tipos else "",
    })


# ---------- Verificación (Percy 03-12-2026): se pide antes de cerrar un trato ----------

def _volver_seguro(request):
    from django.utils.http import url_has_allowed_host_and_scheme
    volver = request.POST.get("volver") or request.GET.get("volver") or ""
    return volver if volver.startswith("/") and url_has_allowed_host_and_scheme(volver, {request.get_host()}) else ""


@login_required
def verificar(request):
    from . import verificacion as verif
    from .models import Verificacion
    perfil = verif.ficha_verificable(request.user)
    if perfil is None and request.user.rol not in verif.ROLES_CUENTA:
        messages.info(request, "Primero crea tu ficha de taller, maquinista o proveedor. Después la verificas aquí.")
        return redirect("directorio:mi_ficha")
    # Percy 07-12-2026: clientes y marcas también se verifican (DNI; la marca además su ficha RUC)
    v = verif.de(perfil) if perfil is not None else verif.de_cuenta(request.user)
    tipo_v = v.tipo
    volver = _volver_seguro(request)
    editable = v.estado in (Verificacion.Estado.BORRADOR, Verificacion.Estado.RECHAZADA)
    if request.method == "POST" and editable:
        if excede(f"verif:{request.user.pk}", 30, 3600):
            messages.error(request, "Hiciste muchos envíos seguidos. Espera unos minutos y vuelve a intentar.")
            return redirect(request.get_full_path())
        errores = []
        tipos_validos = {t for t, _ in v.documentos.model.Tipo.choices}
        for clave in request.FILES:
            tipo = clave.removeprefix("doc_")
            if tipo == "local":  # «Soy dueño» / «Alquilo»
                tipo = "propiedad" if request.POST.get("tipo_local") == "propiedad" else "alquiler"
            if clave.startswith("doc_") and tipo in tipos_validos:
                errores += verif.agregar(v, tipo, request.FILES.getlist(clave))
        cambios = []
        if verif.tiene_numeros(perfil):
            for campo in ("num_maquinas", "num_personas"):
                valor = (request.POST.get(campo) or "").strip()
                if valor.isdigit() and 0 < int(valor) <= 999:
                    setattr(v, campo, int(valor))
                    cambios.append(campo)
                elif valor:
                    errores.append("Escribe la cantidad de máquinas y de personas en números.")
        if verif.tiene_video(perfil):
            try:
                v.video_url = verif.validar_video_url(request.POST.get("video_url"))
                cambios.append("video_url")
            except ValueError as e:
                errores.append(str(e))
        v.permiso_fotos = request.POST.get("permiso_fotos") == "1"
        v.save(update_fields=cambios + ["permiso_fotos"])
        for e in dict.fromkeys(errores):
            messages.error(request, e)
        if "enviar" in request.POST and not errores:
            falta = verif.enviar(v, request)
            if falta:
                messages.warning(request, "Guardamos lo que subiste. Para enviarla falta: " + "; ".join(falta) + ".")
            else:
                messages.success(request, "¡Listo! Enviamos tu verificación. La revisamos en unas horas y te avisamos en el chat.")
                if volver:
                    return redirect(volver)
        elif not errores:
            messages.success(request, "Guardado. Cuando tengas todo, toca «Enviar a revisión».")
        return redirect(request.path + (("?" + urlencode({"volver": volver})) if volver else ""))
    lista = verif.checklist(v)
    return render(request, "directorio/verificar.html", {
        "perfil": perfil, "v": v, "lista": lista, "editable": editable, "volver": volver,
        "listos": sum(1 for c in lista if c["listo"]), "opcionales": verif.OPCIONALES.get(tipo_v, []),
        "docs_opcionales": [d for d in v.documentos.all() if d.tipo in {t for t, _ in verif.OPCIONALES.get(tipo_v, [])}],
        "pide_permiso": tipo_v in (Tipo.TALLER, Tipo.PROVEEDOR, Tipo.MAQUINISTA),
        "tiene_numeros": verif.tiene_numeros(perfil), "tiene_video": verif.tiene_video(perfil), "tipo_v": tipo_v,
        "maquinas": list(perfil.maquinas.filter(cantidad__gt=0).select_related("tipo").order_by("-cantidad", "tipo__nombre")) if perfil else [],
        "max_pdf": verif.MAX_PDF_MB, "max_por_tipo": verif.MAX_POR_TIPO,
    })


@login_required
@require_POST
def verificar_quitar(request, pk):
    from .models import DocumentoVerificacion, Verificacion
    doc = get_object_or_404(DocumentoVerificacion, Q(verificacion__perfil__dueno=request.user) | Q(verificacion__usuario=request.user), pk=pk)
    if doc.verificacion.estado not in (Verificacion.Estado.BORRADOR, Verificacion.Estado.RECHAZADA):
        messages.error(request, "Tu verificación ya está enviada: no se puede cambiar mientras la revisamos.")
    else:
        doc.archivo.delete(save=False)
        doc.delete()
        messages.success(request, "Archivo quitado.")
    volver = _volver_seguro(request)
    return redirect(reverse("directorio:verificar") + (("?" + urlencode({"volver": volver})) if volver else ""))
