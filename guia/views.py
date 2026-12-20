import re

from django.core.cache import cache
from django.db.models import Count, Prefetch, Q
from django.http import QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode

from avisos.models import Aviso
from comunidad.models import Post, Respuesta, rango_precios
from directorio.busqueda import Busqueda
from directorio.models import RUTA_TIPO, Perfil, Rubro, Tipo, TipoMaquina, Zona, q_reciente, q_registrado
from directorio.views import TITULOS

from .models import Articulo, PrecioReferencia

from sitio.templatetags.chambatex import INSIGNIA_TIPO  # noqa: E402  (25-11-2026: un ícono por tipo en todo el sitio)
ICONOS_TIPO = {t: v[0] for t, v in INSIGNIA_TIPO.items()}
DESC_TIPO = {
    Tipo.TALLER: "Confeccionan tus prendas", Tipo.MAQUINISTA: "Rectistas, remalladoras, recubridoras",
    Tipo.PROVEEDOR: "Bordado, estampado, corte, ojal y botón", Tipo.TIENDA: "Máquinas, repuestos, telas y avíos",
}


def _secciones():
    """Las 4 partes del directorio con cuántas fichas tiene cada una (5 min en caché)."""
    def calcular():
        n = dict(Perfil.objects.registrados().values_list("tipo").annotate(n=Count("id")))
        cortos = {Tipo.TIENDA: "Tiendas"}
        return [{"ruta": RUTA_TIPO[t], "titulo": cortos.get(t, TITULOS[t]), "icono": ICONOS_TIPO[t],
                 "desc": DESC_TIPO[t], "n": n.get(t, 0)} for t in Tipo]
    return cache.get_or_set("guia:secciones", calcular, 300)


def _hero_imagen():
    """Foto textil real para el hero de la portada (council 04-12-2026: foto real, no gradiente).
    Busca: 1) anuncio reciente con foto, 2) taller con foto, 3) maquinista con foto."""
    from directorio.models import Perfil
    from directorio.busqueda import buscan_personal

    # Anuncio reciente con foto
    qs = Perfil.objects.recientes().filter(ultimo_anuncio__isnull=False).exclude(enlaces=[]).select_related("zona").prefetch_related("fotos")
    for p in qs[:20]:
        if p.portada_anuncio:
            return p.portada_anuncio

    # Taller con foto
    taller = Perfil.objects.recientes().filter(tipo=Tipo.TALLER).exclude(fotos__isnull=False).first()
    if taller and taller.fotos.exists():
        return taller.fotos.first().imagen.url

    # Maquinista con foto
    maquinista = Perfil.objects.recientes().filter(tipo=Tipo.MAQUINISTA).exclude(fotos__isnull=False).first()
    if maquinista and maquinista.fotos.exists():
        return maquinista.fotos.first().imagen.url

    return None


def _foto_aviso_cliente():
    """Foto real de un cliente que busca taller. Primero la muestra que subió al aviso;
    si no, la foto del aviso. Los pedidos importados de Facebook no tienen foto por privacidad."""
    for aviso in (Aviso.vigentes().filter(tipo=Aviso.Tipo.TALLER, autor__isnull=False)
                  .prefetch_related("adjuntos").order_by("-creado")[:12]):
        for adjunto in aviso.adjuntos.all():
            if adjunto.tipo == "foto" and adjunto.archivo:
                return adjunto.archivo.url
        if aviso.imagen:
            return aviso.imagen.url
    return None


def _momento_cartel(perfil):
    """Fecha y hora (AAAA-MM-DDTHH:MM, hora local) que muestra el cartel de la pizarra, para ordenar por ella."""
    avisos = perfil.avisos_personal
    if avisos:
        return timezone.localtime(avisos[0].creado).strftime("%Y-%m-%dT%H:%M")
    m = perfil.ultimo_anuncio_momento
    return (m or {}).get("iso", "") if m else ""


def _pizarra_por_momento(perfiles):
    return sorted(perfiles, key=_momento_cartel, reverse=True)


def _portada_real():
    """Lo que la portada muestra con datos reales del buscador: talleres que buscan personal esta semana,
    prendas y servicios con más fichas. 5 min en caché (el listado cambia una vez al día)."""
    from directorio.busqueda import buscan_personal
    from directorio.maquinas import items_talleres, items_venta
    from directorio.models import Prenda, Servicio

    def calcular():
        talleres = Perfil.objects.recientes().filter(tipo=Tipo.TALLER)
        chamba_qs = buscan_personal(talleres)

        # Fotos reales para los 4 atajos (council 04-12-2026: MÁS IMÁGENES, menos texto)
        # Busco taller: taller con foto
        taller_con_foto = Perfil.objects.recientes().filter(tipo=Tipo.TALLER).exclude(fotos__isnull=False).first()
        if not taller_con_foto:
            taller_con_foto = Perfil.objects.recientes().filter(tipo=Tipo.TALLER).first()

        # Busco chamba: taller que busca personal con foto
        chamba_con_foto = chamba_qs.exclude(fotos__isnull=False).first()
        if not chamba_con_foto:
            chamba_con_foto = chamba_qs.first()

        # Busco personal: maquinista con foto
        personal_con_foto = Perfil.objects.recientes().filter(tipo=Tipo.MAQUINISTA).exclude(fotos__isnull=False).first()
        if not personal_con_foto:
            personal_con_foto = Perfil.objects.recientes().filter(tipo=Tipo.MAQUINISTA).first()

        # Busco máquina: máquina en venta con foto
        from directorio.maquinas import items_venta
        maquina_con_foto = None
        for m in items_venta("maquina"):
            if m.foto:
                maquina_con_foto = m
                break

        from avisos.models import PedidoVisto
        foto_cliente = _foto_aviso_cliente()

        # Claude 08-12-2026 (Percy «el mural se puede aprovechar más, sobre todo en desktop»): qué puestos y zonas piden más.
        # Percy 13-12-2026 («¿la cantidad es de acuerdo a los leads y linkea bien?»): se cuentan AVISOS con los mismos filtros
        # de /avisos/, así cada número es exactamente lo que se ve al tocarlo. Todo lo vigente, sin recortar por fecha:
        # con 14 días «Muestrista» decía 2 aquí y 11 en Avisos («que sea la totalidad, porque confunde»).
        from avisos import filtros as filtros_av
        sin_filtros = QueryDict("")
        personal = Aviso.vigentes().filter(tipo=Aviso.Tipo.PERSONAL)
        grupos = {g["clave"]: g["opciones"] for g in filtros_av.grupos(personal, sin_filtros, Aviso.Tipo.PERSONAL)}
        chamba_oficios = grupos.get("oficio", [])[:8]  # Percy 13-12-2026: también «Ayudante / habilitador» (la totalidad)
        chamba_zonas = grupos.get("zona", [])[:8]

        return {
            "chamba_oficios": chamba_oficios,
            "chamba_zonas": chamba_zonas,
            "n_chamba": personal.count(),
            "n_clientes": (Aviso.vigentes().filter(tipo=Aviso.Tipo.TALLER, autor__isnull=False).count()
                           + PedidoVisto.resumen()["total"]),
            # pizarra de carteles (council UI 25-11-2026): primero los que dicen qué oficio buscan
            # Percy 14-12-2026: el orden debe coincidir con la fecha y hora que muestra cada cartel (la del aviso, o la
            # del último anuncio del taller si no tiene aviso), del más nuevo al más viejo. Antes: -ultimo_anuncio, -id.
            "chamba": _pizarra_por_momento(chamba_qs.select_related("zona")
                                           .prefetch_related("prendas", "busca_personal", "fotos", "maquinas")
                                           .order_by("-ultimo_anuncio", "-id")[:30])[:24],
            "prendas_top": list(Prenda.objects.filter(activo=True)
                                .annotate(n=Count("perfiles", filter=q_registrado("perfiles__") & Q(perfiles__tipo=Tipo.TALLER)))
                                .filter(n__gt=0).order_by("-n")[:8]),
            # 18-11-2026 (Percy: «no llama la atención, todo estático»): anuncios recientes con foto y un muro de avatares
            "recientes": _recientes(),
            "n_wa": Perfil.objects.recientes().exclude(whatsapp_anuncio="").count() + Perfil.objects.recientes().filter(dueno__isnull=False).count(),
            "n_fotos": sum(1 for e in Perfil.objects.recientes().exclude(enlaces=[]).values_list("enlaces", flat=True)
                           for x in e if x.get("img")),
            "servicios_top": list(Servicio.objects.filter(activo=True)
                                  .annotate(n=Count("proveedores", filter=q_registrado("proveedores__")))
                                  .filter(n__gt=0).order_by("-n")[:8]),
            "maquinas_top": maquinas_top(),  # Percy 27-11-2026: cuenta máquinas en venta (no tiendas), como /maquinas/
            "insumos_top": list(Rubro.objects.filter(activo=True).exclude(slug__icontains="maquina").exclude(slug__icontains="repuesto")
                                .annotate(n=Count("tiendas", filter=q_registrado("tiendas__")
                                                  & Q(tiendas__tipo=Tipo.TIENDA)))
                                .filter(n__gt=0).order_by("-n")[:8]),
            "mas_taller": _mas_para_tu_taller(),
            # Percy 07-12-2026: el atajo «Busco máquina» lleva a los avisos de máquinas en venta (council UX: el número dice lo mismo)
        "n_maquinas": Aviso.vigentes().filter(tipo="venta", categoria="maquina").count(),
            "n_personal": Perfil.objects.registrados().filter(tipo=Tipo.MAQUINISTA).count(),  # atajo «Busco personal»
            # Fotos para atajos (council 04-12-2026 BLOQUEANTE)
            "atajos": {
                "taller": {"foto": taller_con_foto.fotos.first().imagen.url if taller_con_foto and taller_con_foto.fotos.exists() else None},
                "chamba": {"foto": chamba_con_foto.fotos.first().imagen.url if chamba_con_foto and chamba_con_foto.fotos.exists() else None},
                # Cliente: foto del aviso/muestra de un cliente, no una foto de chamba
                "clientes": {"foto": foto_cliente or (chamba_con_foto.fotos.first().imagen.url if chamba_con_foto and chamba_con_foto.fotos.exists() else None)},
                "personal": {"foto": personal_con_foto.fotos.first().imagen.url if personal_con_foto and personal_con_foto.fotos.exists() else None},
                "maquina": {"foto": maquina_con_foto.foto if maquina_con_foto and maquina_con_foto.foto else None},
            },
            # Hero image: foto textil real (council 04-12-2026 BLOQUEANTE)
            "hero_img": _hero_imagen(),
        }
    return cache.get_or_set("guia:portada_real:v6", calcular, 300)


def _mas_para_tu_taller():
    """Percy 29-11-2026: además de chamba, talleres y servicios, la portada lleva a máquinas, técnicos, cursos de
    costura y proveedores de hilos e insumos. Cada acceso dice cuántos hay; si aún no hay, invita a publicar."""
    from directorio.maquinas import items_venta
    from directorio.models import Servicio
    recientes = Perfil.objects.registrados()  # Percy 07-12-2026: el Directorio cuenta solo registrados
    n_servicio = lambda slug: recientes.filter(tipo=Tipo.PROVEEDOR, servicios__slug=slug).distinct().count()
    insumos = Rubro.objects.filter(activo=True).exclude(slug__icontains="maquina").exclude(slug__icontains="repuesto")
    n_insumos = recientes.filter(tipo=Tipo.TIENDA, rubros__in=insumos).distinct().count()
    hay = set(Servicio.objects.filter(activo=True, slug="tecnico-de-maquinas").values_list("slug", flat=True))
    # Claude 01-12-2026 (Percy: «hay 2 veces máquinas»): Máquinas ya es el atajo «Busco máquina»; su cuenta va ahí
    accesos = [
        # Percy 14-12-2026: «queremos impulsar los cursos»; antes este acceso llevaba al directorio, no a /cursos/
        {"clave": "cursos", "titulo": "Cursos y clases", "icono": "ph-book-open", "url": reverse("cursos:lista"), "n": 0, "cuenta": ("", ""),
         "vacio": "Aprende a coser, ordena tu taller o saca tu marca"},
        # Percy 01-12-2026: el atajo de servicios pasó a «Busco personal»; servicios queda aquí, primero
        {"clave": "servicios", "titulo": "Servicios", "icono": "ph-scissors",
         "url": reverse("directorio:explorar", args=["proveedores"]),
         "n": recientes.filter(tipo=Tipo.PROVEEDOR).count(), "cuenta": ("{n} de bordado, estampado y más", "{n} de bordado, estampado y más"),
         "vacio": "Bordado, estampado, corte y más"},
        {"clave": "tecnico", "titulo": "Técnico de máquinas", "icono": "ph-wrench",
         "url": reverse("directorio:explorar", args=["proveedores"]) + "?servicio=tecnico-de-maquinas",
         "n": n_servicio("tecnico-de-maquinas"), "cuenta": ("{n} repara y da mantenimiento", "{n} reparan y dan mantenimiento"), "vacio": "Reparación y mantenimiento",
         "solo_si": "tecnico-de-maquinas"},
        {"clave": "insumos", "titulo": "Hilos e insumos", "icono": "ph-needle",
         "url": reverse("directorio:explorar", args=["tiendas"]) + "?" + "&".join(f"rubro={r}" for r in insumos.values_list("slug", flat=True)),
         "n": n_insumos, "cuenta": ("{n} proveedor de telas, hilos y avíos", "{n} proveedores de telas, hilos y avíos"), "vacio": "Telas, hilos y avíos: publica tu tienda"},
    ]
    salida = []
    for a in accesos:
        if a.get("solo_si") and a["solo_si"] not in hay:
            continue
        # council UX: «1 proveedor» se lee como «aquí no hay nada»; con menos de 3 se dice qué es e invita
        a["bajada"] = a["cuenta"][a["n"] != 1].format(n=f"{a['n']:,}") if a["n"] >= 3 else a["vacio"]
        salida.append(a)
    return salida


def _recientes(cuantos=12):
    """Las fichas que anunciaron más recién y tienen foto del anuncio (para el carrusel y el muro de la portada)."""
    qs = (Perfil.objects.recientes().filter(ultimo_anuncio__isnull=False).exclude(enlaces=[])
          .select_related("zona", "especialidad").prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo", "busca_personal")
          .order_by("-ultimo_anuncio", "-id")[:cuantos * 4])
    salida, vistas = [], set()
    for p in qs:  # el mismo afiche puede salir en dos fichas: se muestra una vez
        if p.portada_anuncio and p.portada_anuncio not in vistas:
            vistas.add(p.portada_anuncio)
            salida.append(p)
    return salida[:cuantos]


def _cotizaciones(limite=12):
    """Rangos de precio que dio la comunidad en «Ayúdame a cotizar» (solo con 2 o más precios)."""
    def calcular():
        salida = []
        con_precio = Respuesta.objects.filter(estado=Post.Estado.PUBLICADO, precio_unitario__isnull=False)
        for p in (Post.objects.filter(tipo=Post.Tipo.COTIZACION, estado=Post.Estado.PUBLICADO, num_respuestas__gte=2)
                  .select_related("prenda").prefetch_related(Prefetch("respuestas", queryset=con_precio, to_attr="con_precio"))
                  .order_by("-creado")[:80]):
            rango = rango_precios([r.precio_unitario for r in p.con_precio])
            if rango:
                salida.append({"post": p, **rango})
            if len(salida) >= limite:
                break
        return salida
    return cache.get_or_set(f"guia:cotizaciones:{limite}", calcular, 300)


def inicio(request):
    hoy = timezone.localdate()
    secciones = _secciones()
    zonas = cache.get_or_set("guia:zonas_top", lambda: list(
        Zona.objects.filter(activo=True).annotate(n=Count("perfiles", filter=q_registrado("perfiles__")))
        .filter(n__gt=0).order_by("-n")[:10]), 300)
    q_home = (request.GET.get("q") or "").strip()[:80]
    autocomplete = None
    if q_home:
        autocomplete = []
        for t in Tipo.values:
            b = Busqueda(t, {"q": q_home})
            qs = b.base().select_related("zona").distinct()[:6]
            autocomplete.append({
                "tipo": t,
                "label": TITULOS[t],
                "items": [{"slug": p.slug, "titulo": p.titulo_publico,
                           "zona": p.zona.nombre if p.zona else "Lima", "tipo": t}
                          for p in qs],
            })
    vitrina = _vitrina()
    portada = _portada_real()
    # council UX 08-12-2026: «Servicios» ya es una puerta de la portada; no se repite en «También en ChambaTex»
    portada["mas_taller"] = [a for a in (portada.get("mas_taller") or []) if a.get("clave") != "servicios"]
    from sitio.models import Curso
    # Percy 14-12-2026: «solo pa el admin» el número de usuarios activos (cuentas activas, sin el personal del sitio)
    n_usuarios = n_en_linea = None
    if request.user.is_authenticated and request.user.is_staff:
        from django.contrib.auth import get_user_model
        n_usuarios = get_user_model().objects.filter(is_active=True, is_staff=False).count()
        from sitio.visitas import usuarios_en_linea
        n_en_linea = usuarios_en_linea()
    return render(request, "guia/inicio.html", {
        **portada,
        "n_usuarios_admin": n_usuarios,
        "n_en_linea": n_en_linea, "presenciales": Curso.objects.filter(activo=True, presencial=True).select_related("requisito")[:2],
        "secciones": secciones,
        "total_fichas": sum(s["n"] for s in secciones),
        "avisos": Aviso.vigentes().select_related("zona", "perfil", "autor")[:4],
        "n_avisos": Aviso.vigentes().count(),
        "posts": Post.objects.filter(estado=Post.Estado.PUBLICADO).order_by("-creado")[:4],
        "precios": PrecioReferencia.objects.filter(activo=True, categoria=PrecioReferencia.Categoria.CONFECCION)[:4],
        "ferias": Articulo.objects.filter(publicado=True, categoria=Articulo.Categoria.FERIA)
                  .filter(Q(fecha_fin__gte=hoy) | Q(fecha_fin__isnull=True, fecha_evento__gte=hoy)).order_by("fecha_evento")[:2],
        "guias": Articulo.objects.filter(publicado=True).exclude(categoria=Articulo.Categoria.FERIA)[:4],
        "zonas": zonas,
        "hay_demo": PrecioReferencia.objects.filter(origen="demo").exists() or Articulo.objects.filter(origen="demo").exists(),
        "pedidos_resumen": _pedidos_resumen(),  # Claude 30-11-2026: bloque «¿Tienes taller?» de la portada
        "destacados": list(Perfil.objects.registrados().filter(destacado_hasta__gt=timezone.now())
                           .select_related("zona", "especialidad").prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo")
                           .order_by("?")[:3]),
        "vitrina": vitrina,
        "vitrina_calificada": bool(vitrina) and all(p.num_resenas for p in vitrina),
    })


def _vitrina(n=3):
    """Claude 08-12-2026 (rediseño denim aprobado por Percy): «Talleres mejor calificados» en la portada.
    Primero los destacados (pagados) y luego los mejor calificados; sin fichas vacías (sin reseñas ni fotos)."""
    base = (Perfil.objects.registrados().filter(tipo="taller")
            .select_related("zona", "especialidad").prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo"))
    elegidos = list(base.filter(destacado_hasta__gt=timezone.now()).order_by("-puntaje_orden")[:n])
    if len(elegidos) < n:
        resto = (base.exclude(pk__in=[p.pk for p in elegidos]).filter(Q(num_resenas__gt=0) | Q(fotos__isnull=False))
                 .distinct().order_by("-puntaje_orden", "-num_resenas"))
        elegidos += list(resto[:n - len(elegidos)])
    if len(elegidos) < n:  # sitio nuevo: completar con los siguientes del Directorio (mismo orden que «Mejor calificados»)
        elegidos += list(base.exclude(pk__in=[p.pk for p in elegidos]).order_by("-puntaje_orden", "-creado")[:n - len(elegidos)])
    return elegidos


def _pedidos_resumen():
    try:
        from avisos.models import PedidoVisto
        return PedidoVisto.resumen()
    except Exception:  # noqa: BLE001 — la portada nunca se cae por esto
        return {"total": 0, "prendas": []}


def buscar(request):
    """Buscador de la portada: lleva a la parte del directorio con más resultados para lo que escribiste."""
    q = (request.GET.get("q") or "").strip()[:80]
    if not q:
        return redirect("directorio:explorar", ruta="talleres")
    # Percy 13-12-2026: «busco personal» / «busco chamba» aquí abrían Talleres con 0 resultados; ahora, sus avisos
    from avisos import buscador
    from directorio.maquinas import Consulta, FiltroMaquinas, items_venta, plano

    tipo_dicho, resto = buscador.interpretar(q)
    consulta = Consulta(resto or q)
    if tipo_dicho == "compra" and (consulta.tipos or consulta.marca or re.search(r"\bmaquinas?\b", plano(resto))):
        destino = {"tipo": "venta", "categoria": "maquina", "b": "1"}
        if resto and plano(resto) not in {"maquina", "maquinas", "maquina de coser", "maquinas de coser"}:
            destino["q"] = resto
        return redirect(f"{reverse('avisos:lista')}?{urlencode(destino)}")
    if tipo_dicho in ("personal", "trabajo", "compra", "venta") and not buscador.nombra_persona(q):
        destino = {"tipo": tipo_dicho, **({"q": resto} if resto else {}), "b": "1"}
        return redirect(f"{reverse('avisos:lista')}?{urlencode(destino)}")
    get = QueryDict(mutable=True)
    get["q"] = resto if tipo_dicho == "personal" and resto else q
    if tipo_dicho == "personal":  # «busco costurera»: quien la ofrece en el Directorio; si no hay nadie, los avisos
        if Busqueda(Tipo.MAQUINISTA, get).contar():
            return redirect(f"/{RUTA_TIPO[Tipo.MAQUINISTA]}/?{get.urlencode()}")
        return redirect(f"{reverse('avisos:lista')}?{urlencode({'tipo': 'personal', 'q': resto, 'b': '1'})}")
    if tipo_dicho == "taller" and resto:  # «busco taller que haga polos» → Talleres con «polos»
        limpio = " ".join(buscador.palabras_pedido(resto))
        get["q"] = limpio or q
        if limpio:
            return redirect(f"/{RUTA_TIPO[Tipo.TALLER]}/?{get.urlencode()}")
    get["q"] = q
    # Percy 27-11-2026: las máquinas tienen su sección; «juki» o «recta automática» llevan a /maquinas/
    c = Consulta(q)
    p = plano(q)
    # Claude 28-11-2026: «remalladora» u «overlock» es una máquina (antes llevaba a Personal). Va a Personal solo si
    # nombra a la persona: «remalladorista», «maquinista de recta», «busco operario», «aprendiz»…
    persona = re.search(r"\b(\w*ista|maquinist\w*|operari\w*|costurer\w*|aprendiz\w*|personal|chamba|trabajo|"
                        r"puesto|necesito|se necesita|cortador(es)?)\b", p)
    # Percy 29-11-2026: «técnico de remalladora» busca quien la repare (no la máquina); «curso de costura» busca
    # quien enseñe. Van directo al servicio, antes que la regla de máquinas (council QA: nunca si busca chamba).
    if not persona and re.search(r"\b(tecnicos?|mecanicos?)\b|\b(repar\w*|mantenimiento)\b.*\b(maquinas?|recta|remalladoras?|overlock)\b", p):
        return redirect(reverse("directorio:explorar", args=["proveedores"]) + "?servicio=tecnico-de-maquinas")
    if not persona and re.search(r"\b(cursos?|academias?)\b|\bclases?\b.*\b(costura|coser|corte|confeccion|moldes?|patronaje|bordado)\b", p):
        return redirect("cursos:lista")  # ahí mismo se enlaza a quien enseña
    if not persona and re.search(r"\bbordados?\b", p) and not re.search(r"\bbordadoras?\b", p):
        return redirect(reverse("directorio:explorar", args=["proveedores"]) + "?" + get.urlencode())
    # Claude 09-12-2026: «estampado», «ojal y botón» nombran el SERVICIO (antes iban a máquinas porque existe la
    # estampadora/ojaladora). A máquinas solo si nombra la máquina («estampadora», «máquina de…») o una marca.
    servicio_dicho = _servicio_nombrado(p)
    if (servicio_dicho and not persona and not c.marca
            and not re.search(r"\w+doras?\b|\bmaquinas?\b|\bbotoneras?\b|\brepuestos?\b", p)):
        return redirect(reverse("directorio:explorar", args=["proveedores"]) + f"?servicio={servicio_dicho.slug}")
    if (c.marca or c.tipos) and not persona:
        return redirect(f"/maquinas/?{get.urlencode()}")
    # Percy 29-11-2026: «hilos», «telas», «avíos» son insumos (tiendas), salvo que nombre un servicio o una prenda
    # («ojales y botones», «corte de tela», «polos tela jersey») y solo si hay tiendas que lo tengan (council QA)
    if (not persona and re.search(r"\b(hilos?|conos?|telas?|avios?|insumos?|cierres?|botones|elasticos?|etiquetas?|marquillas?)\b", p)
            and not _nombra_servicio_o_prenda(p)):
        # Percy 29-11-2026 «corrige todo»: aunque aún haya pocas tiendas, «telas» no debe abrir máquinas en venta
        return redirect(f"/{RUTA_TIPO[Tipo.TIENDA]}/?{get.urlencode()}")
    conteos = [(Busqueda(t, get).contar(), -i, RUTA_TIPO[t]) for i, t in enumerate(Tipo)]
    # Claude 09-12-2026 (council arquitectura): las ~480 máquinas en venta ganaban siempre por número a los talleres
    # («polos», «gamarra», «busco taller» → máquinas). Solo compiten si el texto nombra una máquina o repuesto.
    if not persona and re.search(r"\b(maquinas?|repuestos?)\b", p):
        conteos.append((len(FiltroMaquinas(get, items_venta("maquina")).resultados), -99, "maquinas"))
    mejor = max(conteos)
    if servicio_dicho and not persona and (not mejor[0] or mejor[2] == "maquinas"):
        # «ojales y botones»: nombra un servicio; antes ganaban las máquinas porque algún anuncio decía «botones»
        return redirect(reverse("directorio:explorar", args=["proveedores"]) + f"?servicio={servicio_dicho.slug}")
    if not mejor[0] and buscador.sugerir(q):  # error de tipeo: Avisos pregunta «¿Quisiste decir…?»
        return redirect(f"{reverse('avisos:lista')}?{urlencode({'q': q})}")
    ruta = mejor[2] if mejor[0] else _seccion_por_palabra(q)
    return redirect(f"/{ruta}/?{get.urlencode()}")


def _servicio_nombrado(p):
    """El servicio del catálogo que nombra el texto plano (la clave más larga gana), o None."""
    from directorio.management.commands.importar_hipertex import buscador
    from directorio.models import Servicio
    t = f" {p} "
    claves = sorted((c for c in buscador(Servicio) if len(c) >= 4 and f" {c}" in t), key=len, reverse=True)
    return buscador(Servicio)[claves[0]] if claves else None


def _nombra_servicio_o_prenda(p):
    """¿El texto (plano) nombra un servicio o una prenda del catálogo? «ojales y botones» → Ojal y botón."""
    from directorio.management.commands.importar_hipertex import buscador
    from directorio.models import Prenda, Servicio
    t = f" {p} "
    return any(len(clave) >= 4 and f" {clave}" in t for modelo in (Servicio, Prenda) for clave in buscador(modelo))


def _seccion_por_palabra(q):
    """Sin resultados en ninguna parte: la sección que corresponde a lo que nombró (tela → tiendas, rectista →
    maquinistas, bordado → servicios). Así ve el «aún no hay…» que le toca y no talleres que no buscó."""
    from directorio.management.commands.importar_hipertex import buscador, encontrar
    from directorio.models import Especialidad, Rubro, Servicio
    from directorio.maquinas import plano
    t = f" {plano(q)} "  # council QA 29-11-2026: «ojales y botones» nombra un servicio (ojal) antes que un insumo (botones)
    if any(len(clave) >= 4 and f" {clave}" in t for clave in buscador(Servicio)):
        return RUTA_TIPO[Tipo.PROVEEDOR]
    for modelo, tipo in ((Rubro, Tipo.TIENDA), (Especialidad, Tipo.MAQUINISTA), (Servicio, Tipo.PROVEEDOR)):
        indice = buscador(modelo)
        if any(encontrar(indice, palabra) for palabra in q.split() if len(palabra) > 3):
            return RUTA_TIPO[tipo]
    return RUTA_TIPO[Tipo.TALLER]


def precios(request):
    cat = request.GET.get("cat")
    if cat not in PrecioReferencia.Categoria.values:
        cat = ""
    qs = PrecioReferencia.objects.filter(activo=True).select_related("prenda", "servicio")
    if cat:
        qs = qs.filter(categoria=cat)
    grupos = []
    for v, e in PrecioReferencia.Categoria.choices:
        filas = [p for p in qs if p.categoria == v]
        if filas:
            grupos.append({"valor": v, "titulo": e, "icono": PrecioReferencia.ICONOS[v], "filas": filas})
    conteo = dict(PrecioReferencia.objects.filter(activo=True).values_list("categoria").annotate(n=Count("id")))
    return render(request, "guia/precios.html", {
        "grupos": grupos, "cat": cat,
        "categorias": [(v, e, conteo.get(v, 0)) for v, e in PrecioReferencia.Categoria.choices],
        "total": sum(conteo.values()),
        "hay_demo": qs.filter(origen="demo").exists(),
        "cotizaciones": _cotizaciones() if cat in ("", "confeccion") else [],
    })


def guias(request):
    cat = request.GET.get("cat")
    if cat not in Articulo.Categoria.values:
        cat = ""
    qs = Articulo.objects.filter(publicado=True)
    conteo = dict(qs.values_list("categoria").annotate(n=Count("id")))
    if cat:
        qs = qs.filter(categoria=cat)
    if cat == Articulo.Categoria.FERIA:
        qs = qs.order_by("fecha_evento")
    return render(request, "guia/guias.html", {
        "articulos": qs, "cat": cat,
        "categorias": [(v, e, conteo.get(v, 0)) for v, e in Articulo.Categoria.choices],
        "total": sum(conteo.values()),
        "hay_demo": qs.filter(origen="demo").exists(),
    })


def articulo(request, slug):
    a = get_object_or_404(Articulo, slug=slug, publicado=True)
    otros = Articulo.objects.filter(publicado=True, categoria=a.categoria).exclude(pk=a.pk)[:3]
    return render(request, "guia/articulo.html", {"a": a, "otros": otros})


def _contar_en_zona(tipo, slug):
    from directorio.busqueda import Busqueda as _B
    from directorio.views import productos_tienda
    b = _B(tipo, QueryDict(f"zona={slug}"))
    return len(productos_tienda(b)) if tipo == Tipo.TIENDA else b.contar()


def zonas(request):
    def calcular():
        filas = []
        for z in (Zona.objects.filter(activo=True)
                  .annotate(**{f"n_{t}": Count("perfiles", filter=q_registrado("perfiles__") & Q(perfiles__tipo=t)) for t in Tipo.values})):
            # Claude 01-12-2026 (auditoría): «Talleres 180» o «Telas e insumos 135» llevaban a 56 y a 0. Cada chip cuenta
            # igual que la sección a la que lleva (Talleres sin los que solo buscan personal, Telas sin máquinas)
            cuentas = [{"ruta": RUTA_TIPO[t], "titulo": TITULOS[t], "icono": ICONOS_TIPO[t],
                        "n": _contar_en_zona(t, z.slug) if getattr(z, f"n_{t}") else 0}
                       for t in Tipo.values]
            filas.append({"zona": z, "cuentas": cuentas, "total": sum(c["n"] for c in cuentas)})
        filas.sort(key=lambda f: (-f["total"], f["zona"].orden, f["zona"].nombre))
        return filas
    filas = cache.get_or_set("guia:zonas", calcular, 300)
    return render(request, "guia/zonas.html", {"filas": filas, "vacias": [f["zona"].nombre for f in filas if not f["total"]]})

def maquinas_top():
    """Tipos principales con más máquinas en talleres registrados (un padre suma a sus hijos: «Recta» = todas las rectas).
    Percy 07-12-2026: /maquinas/ ya no son ventas."""
    from directorio.maquinas import items_talleres
    tipos = list(TipoMaquina.objects.filter(activo=True).select_related("padre"))
    raiz = {t.slug: (t.padre.slug if t.padre_id else t.slug) for t in tipos}
    nombres = {t.slug: t.nombre for t in tipos if not t.padre_id}
    cuentas = {}
    for i in items_talleres():
        for slug in {raiz.get(s, s) for s in i.tipos}:
            cuentas[slug] = cuentas.get(slug, 0) + 1
    return [{"slug": s, "nombre": nombres.get(s, s), "n": n}
            for s, n in sorted(cuentas.items(), key=lambda x: -x[1]) if s in nombres][:8]
