import re

from django.core.cache import cache
from django.db.models import Count, Prefetch, Q
from django.http import QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from avisos.models import Aviso
from comunidad.models import Post, Respuesta, rango_precios
from directorio.busqueda import Busqueda
from directorio.models import RUTA_TIPO, Perfil, Rubro, Tipo, TipoMaquina, Zona, q_reciente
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
        n = dict(Perfil.objects.recientes().values_list("tipo").annotate(n=Count("id")))
        cortos = {Tipo.TIENDA: "Tiendas"}
        return [{"ruta": RUTA_TIPO[t], "titulo": cortos.get(t, TITULOS[t]), "icono": ICONOS_TIPO[t],
                 "desc": DESC_TIPO[t], "n": n.get(t, 0)} for t in Tipo]
    return cache.get_or_set("guia:secciones", calcular, 300)


def _portada_real():
    """Lo que la portada muestra con datos reales del buscador: talleres que buscan personal esta semana,
    prendas y servicios con más fichas. 5 min en caché (el listado cambia una vez al día)."""
    from directorio.busqueda import buscan_personal
    from directorio.models import Prenda, Servicio

    def calcular():
        talleres = Perfil.objects.recientes().filter(tipo=Tipo.TALLER)
        chamba_qs = buscan_personal(talleres)
        return {
            "n_chamba": chamba_qs.count(),
            # pizarra de carteles (council UI 25-11-2026): primero los que dicen qué oficio buscan
            "chamba": sorted(chamba_qs.select_related("zona").prefetch_related("prendas", "busca_personal", "fotos", "maquinas")
                             .order_by("-ultimo_anuncio", "-id")[:14], key=lambda p: not p.busca_personal.all()),
            "prendas_top": list(Prenda.objects.filter(activo=True)
                                .annotate(n=Count("perfiles", filter=q_reciente("perfiles__") & Q(perfiles__tipo=Tipo.TALLER)))
                                .filter(n__gt=0).order_by("-n")[:8]),
            # 18-11-2026 (Percy: «no llama la atención, todo estático»): anuncios recientes con foto y un muro de avatares
            "recientes": _recientes(),
            "n_wa": Perfil.objects.recientes().exclude(whatsapp_anuncio="").count() + Perfil.objects.recientes().filter(dueno__isnull=False).count(),
            "n_fotos": sum(1 for e in Perfil.objects.recientes().exclude(enlaces=[]).values_list("enlaces", flat=True)
                           for x in e if x.get("img")),
            "servicios_top": list(Servicio.objects.filter(activo=True)
                                  .annotate(n=Count("proveedores", filter=q_reciente("proveedores__")))
                                  .filter(n__gt=0).order_by("-n")[:8]),
            "maquinas_top": maquinas_top(),  # Percy 27-11-2026: cuenta máquinas en venta (no tiendas), como /maquinas/
            "insumos_top": list(Rubro.objects.filter(activo=True).exclude(slug__icontains="maquina").exclude(slug__icontains="repuesto")
                                .annotate(n=Count("tiendas", filter=q_reciente("tiendas__")
                                                  & Q(tiendas__tipo=Tipo.TIENDA)))
                                .filter(n__gt=0).order_by("-n")[:8]),
        }
    return cache.get_or_set("guia:portada_real", calcular, 300)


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
        Zona.objects.filter(activo=True).annotate(n=Count("perfiles", filter=q_reciente("perfiles__")))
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
    return render(request, "guia/inicio.html", {
        **_portada_real(),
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
        "destacados": list(Perfil.objects.recientes().filter(destacado_hasta__gt=timezone.now())
                           .select_related("zona", "especialidad").prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo")
                           .order_by("?")[:3]),
    })


def buscar(request):
    """Buscador de la portada: lleva a la parte del directorio con más resultados para lo que escribiste."""
    q = (request.GET.get("q") or "").strip()[:80]
    if not q:
        return redirect("directorio:explorar", ruta="talleres")
    get = QueryDict(mutable=True)
    get["q"] = q
    conteos = [(Busqueda(t, get).contar(), -i, RUTA_TIPO[t]) for i, t in enumerate(Tipo)]
    # Percy 27-11-2026: las máquinas tienen su sección; «juki» o «recta automática» llevan a /maquinas/
    from directorio.maquinas import FiltroMaquinas, items_venta
    from directorio.maquinas import Consulta, plano
    c = Consulta(q)
    # Claude 28-11-2026: «remalladora» u «overlock» es una máquina (antes llevaba a Personal). Va a Personal solo si
    # nombra a la persona: «remalladorista», «maquinista de recta», «busco operario»…
    persona = re.search(r"\b(\w*ista|maquinist\w*|operari\w*|costurer\w*|personal|chamba|trabajo|"
                                      r"puesto|necesito|se necesita|cortador(es)?)\b", plano(q))
    if (c.marca or c.tipos) and not persona:
        return redirect(f"/maquinas/?{get.urlencode()}")
    if not persona:  # «remalladorista» busca personas, aunque «remall…» también nombre una máquina
        conteos.append((len(FiltroMaquinas(get, items_venta("maquina")).resultados), -99, "maquinas"))
    mejor = max(conteos)
    ruta = mejor[2] if mejor[0] else _seccion_por_palabra(q)
    return redirect(f"/{ruta}/?{get.urlencode()}")


def _seccion_por_palabra(q):
    """Sin resultados en ninguna parte: la sección que corresponde a lo que nombró (tela → tiendas, rectista →
    maquinistas, bordado → servicios). Así ve el «aún no hay…» que le toca y no talleres que no buscó."""
    from directorio.management.commands.importar_hipertex import buscador, encontrar
    from directorio.models import Especialidad, Rubro, Servicio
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


def zonas(request):
    def calcular():
        filas = []
        for z in (Zona.objects.filter(activo=True)
                  .annotate(**{f"n_{t}": Count("perfiles", filter=q_reciente("perfiles__") & Q(perfiles__tipo=t)) for t in Tipo.values})):
            cuentas = [{"ruta": RUTA_TIPO[t], "titulo": TITULOS[t], "icono": ICONOS_TIPO[t], "n": getattr(z, f"n_{t}")}
                       for t in Tipo.values]
            filas.append({"zona": z, "cuentas": cuentas, "total": sum(c["n"] for c in cuentas)})
        filas.sort(key=lambda f: (-f["total"], f["zona"].orden, f["zona"].nombre))
        return filas
    filas = cache.get_or_set("guia:zonas", calcular, 300)
    return render(request, "guia/zonas.html", {"filas": filas, "vacias": [f["zona"].nombre for f in filas if not f["total"]]})

def maquinas_top():
    """Tipos principales con más máquinas en venta ahora (un padre suma a sus hijos: «Recta» = todas las rectas)."""
    from directorio.maquinas import items_venta
    tipos = list(TipoMaquina.objects.filter(activo=True).select_related("padre"))
    raiz = {t.slug: (t.padre.slug if t.padre_id else t.slug) for t in tipos}
    nombres = {t.slug: t.nombre for t in tipos if not t.padre_id}
    cuentas = {}
    for i in items_venta("maquina"):
        for slug in {raiz.get(s, s) for s in i.tipos}:
            cuentas[slug] = cuentas.get(slug, 0) + 1
    return [{"slug": s, "nombre": nombres.get(s, s), "n": n}
            for s, n in sorted(cuentas.items(), key=lambda x: -x[1]) if s in nombres][:8]
