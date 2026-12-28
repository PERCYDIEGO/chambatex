"""Búsqueda y filtros del directorio.

Cada grupo de filtros se define una sola vez aquí; la vista, el panel de filtros
(con cuántos resultados deja cada opción) y los chips de filtros activos salen de
esta definición. Para agregar un filtro nuevo basta con sumar un `Grupo`.
"""
from dataclasses import dataclass, field
from urllib.parse import urlencode

from django.conf import settings
import hashlib

from django.core.cache import cache
from django.db.models import Case, Count, Exists, F, IntegerField, OuterRef, Q, Value, When
from django.utils import timezone

from .verificacion import q_vigente
from .models import Especialidad, FotoPerfil, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, Tipo, TipoMaquina, Zona


@dataclass
class Opcion:
    valor: str
    etiqueta: str
    n: int = 0
    activa: bool = False


@dataclass
class Grupo:
    clave: str
    titulo: str
    multiple: bool
    tipos: tuple
    opciones: list = field(default_factory=list)
    neutro: str = ""  # etiqueta de la opción "Todos" en grupos de una sola opción


GRUPOS = [
    ("zona", "Zona", True, (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR, Tipo.TIENDA)),
    ("rubro", "Qué vende", True, (Tipo.TIENDA,)),
    # Percy 27-11-2026: tipo de máquina, marca y estado se filtran por máquina en /maquinas/ (directorio/maquinas.py)
    ("personal", "Chamba", False, (Tipo.TALLER,)),
    ("prenda", "Prendas", True, (Tipo.TALLER,)),
    ("especialidad", "Oficios", True, (Tipo.MAQUINISTA,)),
    ("servicio", "Servicio", True, (Tipo.PROVEEDOR,)),
    ("disp", "Disponibilidad", False, (Tipo.MAQUINISTA,)),
    ("min", "Calificación", False, (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR, Tipo.TIENDA)),
    ("verif", "Confianza", False, (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR, Tipo.TIENDA)),
]
RUBROS_MAQUINA = Q(slug__icontains="maquina") | Q(slug__icontains="repuesto")
MINIMOS = [("4.5", "4.5 o más"), ("4", "4.0 o más"), ("3", "3.0 o más")]
CACHE_S = 120
ORDENES = [("mejor", "Mejor calificados"), ("resenas", "Más reseñas"), ("nuevos", "Más nuevos"),
           ("creacion", "Ficha más nueva")]


def _filtrar(qs, clave, valores):
    if not valores:
        return qs
    if clave == "zona":
        return qs.filter(zona__slug__in=valores)
    if clave == "prenda":
        return qs.filter(prendas__slug__in=valores)
    if clave == "especialidad":
        return qs.filter(Q(especialidad__slug__in=valores) | Q(otros_oficios__slug__in=valores))
    if clave == "servicio":
        return qs.filter(servicios__slug__in=valores)
    if clave == "rubro":
        return qs.filter(rubros__slug__in=valores)
    if clave == "maquina":
        return qs.filter(maquinas__foto__gt="", maquinas__tipo__slug__in=valores)
    if clave == "marca":
        marca_q = Q()
        for marca in valores:
            marca_q |= Q(maquinas__foto__gt="", maquinas__marca__iexact=marca)
        return qs.filter(marca_q)
    if clave == "estado":
        return qs.filter(maquinas__foto__gt="", maquinas__estado__in=valores)
    if clave == "disp":
        return qs.filter(disponibilidad=valores[0])
    if clave == "min":
        try:
            return qs.filter(promedio__gte=float(valores[0]), num_resenas__gt=0)
        except ValueError:
            return qs
    if clave == "verif":
        if "doc" in valores:
            return qs.filter(q_vigente())
        return qs.filter(verificado=True)
    if clave == "personal":
        return buscan_personal(qs)
    return qs


def buscan_personal(qs):
    """Talleres que buscan personal ahora: su ficha lo dice o su anuncio es de las últimas 2 semanas."""
    from django.utils import timezone
    from datetime import timedelta
    reciente = timezone.localdate() - timedelta(days=14)
    # 19-11-2026: también el que tiene un aviso «busca personal» vigente (importado o propio), aunque no se sepa el puesto
    from avisos.models import Aviso
    puesto = Exists(Perfil.busca_personal.through.objects.filter(perfil_id=OuterRef("pk")))
    aviso = Exists(Aviso.objects.filter(perfil_id=OuterRef("pk"), tipo="personal", estado="activo", vence__gt=timezone.now()))
    return qs.filter((puesto & (Q(tiene_dueno=True) | Q(ultimo_anuncio__gte=reciente))) | aviso)  # Exists: sin distinct (council QA)


def _texto(qs, q):
    q = (q or "").strip()
    if not q:
        return qs
    if settings.ES_POSTGRES:
        from django.contrib.postgres.search import SearchQuery, SearchVector
        vector = (SearchVector("nombre", weight="A", config="spanish") + SearchVector("descripcion", weight="B", config="spanish")
                   + SearchVector("prendas__nombre", "especialidad__nombre", "otros_oficios__nombre", "servicios__nombre", "rubros__nombre", "zona__nombre", weight="A", config="spanish"))
        return qs.annotate(busqueda=vector).filter(Q(busqueda=SearchQuery(q, config="spanish")) | Q(nombre__icontains=q))
    filtro = Q()
    for palabra in q.split()[:6]:
        filtro &= (Q(nombre__icontains=palabra) | Q(descripcion__icontains=palabra) | Q(zona__nombre__icontains=palabra)
                   | Q(prendas__nombre__icontains=palabra) | Q(prendas__sinonimos__icontains=palabra)
                   | Q(especialidad__nombre__icontains=palabra) | Q(especialidad__sinonimos__icontains=palabra)
                   | Q(otros_oficios__nombre__icontains=palabra) | Q(otros_oficios__sinonimos__icontains=palabra)
                   | Q(servicios__nombre__icontains=palabra) | Q(servicios__sinonimos__icontains=palabra)
                    | Q(rubros__nombre__icontains=palabra) | Q(rubros__sinonimos__icontains=palabra)
                    | (Q(maquinas__foto__gt="") & (Q(maquinas__tipo__nombre__icontains=palabra) | Q(maquinas__marca__icontains=palabra)
                    | Q(maquinas__estado__icontains=palabra))))
    return qs.filter(filtro)


class Busqueda:
    def __init__(self, tipo: str, get):
        self.tipo = tipo
        self.q = (get.get("q") or "").strip()[:80]
        self.orden = get.get("orden") if get.get("orden") in dict(ORDENES) else "mejor"
        self.grupos_def = [g for g in GRUPOS if tipo in g[3]]
        self.valores = {clave: [v for v in get.getlist(clave) if v][: (20 if multiple else 1)]
                        for clave, _, multiple, _ in self.grupos_def}

    def base(self):
        qs = Perfil.objects.registrados().filter(tipo=self.tipo)  # Percy 07-12-2026: solo registrados en ChambaTex
        if self.tipo == Tipo.TIENDA:  # Percy 27-11-2026: aquí solo telas e insumos; las máquinas tienen su sección
            qs = qs.filter(rubros__in=Rubro.objects.exclude(RUBROS_MAQUINA)).distinct()
        return _texto(qs, self.q)

    def aplicar(self, qs, excepto=None):
        for clave, valores in self.valores.items():
            if clave != excepto:
                qs = _filtrar(qs, clave, valores)
        # Percy 19-11-2026: en Talleres salen los que dan servicio; el que solo publicó «se necesita costurero» está en
        # Avisos y en el filtro «Buscan personal» (su conteo sí lo cuenta: excepto == "personal")
        if self.tipo == "taller" and not self.valores.get("personal") and excepto != "personal":
            qs = qs.filter(Q(da_servicio=True) | Q(tiene_dueno=True))  # la reclamada siempre sale (council QA)
        return qs

    def resultados(self):
        qs = self.aplicar(self.base()).distinct()
        previos = ["vacia", "-verif_doc", "-tiene_dueno"]
        if self.orden == "creacion":  # Percy 28-12-2026: por fecha de ficha sin saltos; solo el plan pagado va antes
            previos = []
        orden = {"mejor": ["-puntaje_orden", "-num_verificadas"],
                 "resenas": ["-num_verificadas", "-num_resenas", "-puntaje_orden"],
                 "nuevos": [F("ultimo_anuncio").desc(nulls_last=True), "-creado"],
                 "creacion": ["-creado"]}[self.orden]
        # quien reclamó su ficha va primero (tiene contacto y más datos); entre las importadas, la que anunció hace poco
        return (qs.select_related("zona", "especialidad", "verificacion").prefetch_related("prendas", "servicios", "rubros", "fotos", "maquinas__tipo", "busca_personal", "otros_oficios")
                .annotate(es_demo=Case(When(origen="demo", then=Value(1)), default=Value(0), output_field=IntegerField()),
                          # embudo 24-11-2026: el plan pagado (o la prueba gratis) sale primero en su lista
                          dest=Case(When(destacado_hasta__gt=timezone.now(), then=Value(1)), default=Value(0), output_field=IntegerField()),
                          # Percy 18-11-2026: «información real y fácil de encontrar»: primero las que tienen WhatsApp
                          # Percy 03-12-2026: la ficha verificada (documentos revisados) va antes que la que no
                          verif_doc=Case(When(q_vigente(), then=Value(1)), default=Value(0), output_field=IntegerField()),
                          con_wa=Case(When(whatsapp_anuncio="", then=Value(0)), default=Value(1), output_field=IntegerField()),
                          # council UX 22-11-2026: la ficha con dueño pero sin descripción, foto ni prendas no va primera
                          vacia=Case(When(Q(tiene_dueno=True, descripcion="", avatar="") & ~Exists(FotoPerfil.objects.filter(perfil_id=OuterRef("pk")))
                                          & ~Exists(Perfil.prendas.through.objects.filter(perfil_id=OuterRef("pk")))
                                          & ~Exists(Perfil.servicios.through.objects.filter(perfil_id=OuterRef("pk"))), then=Value(1)),
                                     default=Value(0), output_field=IntegerField()))
                .order_by("es_demo", "-dest", *previos, *orden, "-con_wa", F("ultimo_anuncio").desc(nulls_last=True), "id"))

    def _llave(self, que):
        firma = repr((self.tipo, self.q, self.orden, sorted(self.valores.items())))
        return f"bus:{que}:{hashlib.md5(firma.encode()).hexdigest()}"

    def contar(self):
        return cache.get_or_set(self._llave("n"), lambda: self.aplicar(self.base()).distinct().count(), CACHE_S)

    def grupos(self):
        """Los conteos del panel se guardan 2 minutos: con miles de fichas no se recalculan en cada visita."""
        return cache.get_or_set(self._llave("g"), self._grupos, CACHE_S)

    def _grupos(self):
        """Grupos del panel con la cantidad de resultados que deja cada opción."""
        salida = []
        for clave, titulo, multiple, _ in self.grupos_def:
            qs = self.aplicar(self.base(), excepto=clave)
            activos = self.valores.get(clave, [])
            g = Grupo(clave, titulo, multiple, ())
            if clave in ("zona", "prenda", "especialidad", "servicio", "rubro"):
                if clave == "especialidad":
                    por_slug = {}
                    for slug, pk in qs.values_list("especialidad__slug", "id"):
                        if slug:
                            por_slug.setdefault(slug, set()).add(pk)
                    for slug, pk in qs.values_list("otros_oficios__slug", "id"):
                        if slug:
                            por_slug.setdefault(slug, set()).add(pk)
                    cuentas = {slug: len(pks) for slug, pks in por_slug.items()}
                    modelo = Especialidad
                else:
                    modelo, campo = {"zona": (Zona, "zona"), "prenda": (Prenda, "prendas"),
                                     "servicio": (Servicio, "servicios"), "rubro": (Rubro, "rubros")}[clave]
                    cuentas = dict(qs.values_list(f"{campo}__slug").annotate(n=Count("id", distinct=True)))
                opciones = modelo.objects.filter(activo=True)
                if clave == "rubro":
                    opciones = opciones.exclude(RUBROS_MAQUINA)  # las máquinas están en /maquinas/
                g.opciones = [Opcion(o.slug, o.nombre, cuentas.get(o.slug, 0), o.slug in activos) for o in opciones]
                g.opciones.sort(key=lambda o: (not o.activa, o.n == 0))
            elif clave == "maquina":
                cuentas = dict(qs.filter(maquinas__foto__gt="").values_list("maquinas__tipo__slug").annotate(n=Count("id", distinct=True)))
                g.opciones = [Opcion(o.slug, o.nombre, cuentas.get(o.slug, 0), o.slug in activos)
                              for o in TipoMaquina.objects.filter(activo=True)]
                g.opciones.sort(key=lambda o: (not o.activa, o.n == 0))
            elif clave == "marca":
                cuentas = dict(qs.filter(maquinas__foto__gt="").exclude(maquinas__marca="").values_list("maquinas__marca").annotate(n=Count("id", distinct=True)))
                g.opciones = [Opcion(m, m, n, m in activos) for m, n in cuentas.items() if m]
                g.opciones.sort(key=lambda o: (not o.activa, -o.n, o.etiqueta.lower()))
            elif clave == "estado":
                cuentas = dict(qs.filter(maquinas__foto__gt="").values_list("maquinas__estado").annotate(n=Count("id", distinct=True)))
                g.opciones = [Opcion(v, e, cuentas.get(v, 0), v in activos) for v, e in MaquinaPerfil.Estado.choices]
            elif clave == "min":
                g.neutro = "Cualquiera"
                n = qs.aggregate(**{f"m{i}": Count("id", distinct=True, filter=Q(promedio__gte=float(v), num_resenas__gt=0))
                                    for i, (v, _) in enumerate(MINIMOS)})
                g.opciones = [Opcion(v, e, n[f"m{i}"], v in activos) for i, (v, e) in enumerate(MINIMOS)]
            elif clave == "disp":
                g.neutro = "Cualquiera"
                g.opciones = [Opcion("ya", "Disponible ya", qs.filter(disponibilidad="ya").distinct().count(), "ya" in activos)]
            elif clave == "personal":
                g.neutro = "Todos"
                g.opciones = [Opcion("1", "Buscan personal ahora", buscan_personal(qs).count(), "1" in activos)]
            elif clave == "verif":
                g.opciones = [Opcion("doc", "Verificados (documentos revisados)", qs.filter(q_vigente()).distinct().count(), "doc" in activos),
                              Opcion("1", "Solo con celular verificado", qs.filter(verificado=True).distinct().count(), "1" in activos)]
            salida.append(g)
        return salida

    def frecuentes(self, grupos=None, get=None):
        """Filtros de uso más frecuente, visibles sin abrir el panel (Percy 24-11-2026).

        Se sacan de los mismos grupos del panel: no hay una segunda lista que se pueda desincronizar.
        Primero los que ya están activos y luego los que más resultados dejan. La URL conserva la búsqueda y el orden.
        """
        grupos = grupos if grupos is not None else self.grupos()
        get = get if get is not None else {}
        prioridad = {
            "taller": (("personal", 1), ("zona", 3), ("prenda", 3), ("min", 1)),
            "maquinista": (("disp", 1), ("zona", 3), ("especialidad", 3), ("min", 1)),
            "proveedor": (("zona", 3), ("servicio", 3), ("min", 1)),
            "tienda": (("rubro", 4), ("zona", 3), ("min", 1)),
        }.get(self.tipo, ())
        por_clave = {g.clave: g for g in grupos}
        salida = []
        for clave, tope in prioridad:
            g = por_clave.get(clave)
            if not g:
                continue
            opciones = sorted(g.opciones, key=lambda o: (not o.activa, o.n == 0, -o.n))[:tope]
            for o in opciones:
                if not o.n and not o.activa:
                    continue
                prefijo = "" if clave in ("personal", "disp", "verif") else f"{g.titulo}: "
                q = get.copy()
                q.pop("pagina", None)
                if o.activa:
                    if hasattr(q, "getlist"):
                        resto = [v for v in q.getlist(clave) if v != o.valor]
                        if resto:
                            q.setlist(clave, resto)
                        else:
                            q.pop(clave, None)
                    else:
                        q.pop(clave, None)
                elif hasattr(q, "appendlist"):
                    if clave in q:
                        q.appendlist(clave, o.valor)
                    else:
                        q.setlist(clave, [o.valor])
                else:
                    q[clave] = o.valor
                params = q.urlencode() if hasattr(q, "urlencode") else urlencode(q, doseq=True)
                salida.append({"clave": clave, "valor": o.valor, "etiqueta": f"{prefijo}{o.etiqueta}",
                               "activa": o.activa, "n": o.n, "url": "?" + params if params else "?"})
        return salida

    def chips(self, grupos):
        """Filtros activos como chips «Grupo: valor ×»."""
        chips = []
        for g in grupos:
            for o in g.opciones:
                if o.activa:
                    chips.append({"clave": g.clave, "valor": o.valor, "texto": f"{g.titulo}: {o.etiqueta}"})
        return chips

    @property
    def hay_filtros(self):
        return bool(self.q or any(self.valores.values()))
