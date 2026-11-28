"""Sección Máquinas (Percy 27-11-2026): cada máquina en venta es su propia tarjeta, con filtros por tipo, marca,
estado, zona y precio. Junta tres fuentes:
  1. publicaciones importadas de vendedores (Perfil tipo tienda, sin dueño, campo `enlaces`), clasificadas por texto;
  2. máquinas que declaró una tienda con dueño en Mi ficha (MaquinaPerfil);
  3. avisos «Vendo» de cualquier persona (Aviso tipo venta, categoría máquina).
Los que BUSCAN comprar salen aparte (avisos «Busco comprar» + publicaciones importadas que piden una máquina).
Son unos cientos de filas: se filtra en Python, sin consultas por tarjeta."""
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.utils import timezone

# --- Clasificador de textos de anuncios -------------------------------------------------------------------------

MARCAS = ["Juki", "Brother", "Siruba", "Jack", "Typical", "Kingter", "Yamata", "Singer", "Pegasus", "Kansai",
          "Zoje", "Gemsy", "Sunstar", "Mitsubishi", "Union Special", "Golden Wheel", "Feiyue", "Willcox", "Yamato",
          "Consew", "Janome", "Pfaff", "Durkopp", "Highlead", "Bruce", "Maqi", "Global", "Texi", "Sewmaq", "Kingtex"]
_ALIAS = {"Sunstar": r"sun\s*star", "Union Special": r"union\s*special", "Golden Wheel": r"golden\s*wheel",
          "Kingtex": r"king\s*tex"}
_MARCAS_RE = [(m, re.compile(r"\b(" + _ALIAS.get(m, m.lower().replace(" ", r"\s*")) + r")\b")) for m in MARCAS]
_RE_INSUMO = re.compile(r"\b(telas?|hilos? (de|para|poliester|algodon)|avios?|cierres?|botones|etiquetas?|marquillas?|"
                        r"bolsas?|empaques?|jersey|algodon|franela|elasticos?|cintas?|maniquies?|rollos? de)\b")

# orden: lo más específico primero. Cada regla: (slug, patrón)
_TIPOS_RE = [
    ("repuestos-y-motores", r"\brepuesto|\bmotor(es)? (servo|para)\b|\bprensatelas?\b|\bpiezas?\b"),
    ("familiar", r"\bfamiliar\b|\bcasera\b|\bdomestica\b|\bde pedal\b"),
    ("multiagujas", r"multiaguja|elastiquera"),
    ("cerradora", r"\bcerradora|pata de gallo|\bde codo\b"),
    ("collaretera", r"collaret"),
    ("tapetera", r"tapeter"),
    ("recubridora", r"recubr|\bcover\b"),
    ("remalladora-5-hilos", r"(remall|overlock|filetead)\w*.{0,40}(5 hilos|cinco hilos|puntada de seguridad|camisera)|"
                            r"(5 hilos|puntada de seguridad).{0,40}(remall|overlock)"),
    ("remalladora-4-hilos", r"(remall|overlock|filetead)\w*.{0,40}(4 hilos|cuatro hilos|mel+[iy]cera|mil+[ei]sera|mel+isera)|"
                            r"\bmel+[iy]cera\b|\bmel+isera\b|\bmil+[ei]sera\b"),
    ("remalladora-3-hilos", r"(remall|overlock|filetead)\w*.{0,40}(3 hilos|tres hilos)"),
    ("remalladora", r"remall|overlock|filetead"),
    ("atracadora", r"atracad"),
    ("ojaladora", r"ojalad"),
    ("botonera", r"botoner"),
    ("pretinadora", r"pretin"),
    ("bordadora", r"bordador"),
    ("cortadora-circular", r"cortadora.{0,20}(circular|disco)"),
    ("cortadora-vertical", r"cortadora|\bpulgadas\b"),
    ("plancha-industrial", r"plancha|mesa vaporizadora"),
    ("estampadora", r"estampad|sublimad|transfer"),
    ("recta-automatica", r"(recta|plana)\w*.{0,40}(automat|corta ?hilos?|computarizad)|(automat|computarizad)\w*.{0,20}(recta|plana)"),
    ("recta-electronica", r"(recta|plana)\w*.{0,60}(electronic|ahorrad|servo|motor directo|direct drive|silencios)"),
    ("recta-mecanica", r"(recta|plana)\w*.{0,40}(mecanic|embrague|clutch)"),
    ("recta", r"\brectas?\b|\bplanas?\b|\b(1|una) aguja\b"),
]
_TIPOS_RE = [(s, re.compile(p)) for s, p in _TIPOS_RE]
# si un texto nombra un subtipo, no se agrega también su padre genérico
_PADRE_DE = {"recta-automatica": "recta", "recta-electronica": "recta", "recta-mecanica": "recta",
             "remalladora-3-hilos": "remalladora", "remalladora-4-hilos": "remalladora", "remalladora-5-hilos": "remalladora"}

_RE_COMPRA = re.compile(r"\b(busco|compro|necesito comprar|quiero comprar|alguien que (tenga|venda)|quien (tenga|venda))\b")
_RE_VENTA = re.compile(r"\b(vendo|se vende|remato|venta de|en venta|liquido|ocasion|oferta)\b")
_RE_EXTRANJERO = re.compile(r"\b(antioquia|colombia|bogota|medellin|itagui|cali|ecuador|guayaquil|bolivia|venezuela|chile)\b")
_RE_NUEVA = re.compile(r"\b(nuev[ao]s?|en caja|sellad[ao]|de paquete)\b")
_RE_SEMI = re.compile(r"\bsemi ?nuev")
_RE_REACOND = re.compile(r"reacondicion|repotenci|restaurad|reparad[ao]s?\b|overhaul")
_RE_USADA = re.compile(r"\b(usad[ao]s?|segunda|buen uso|de uso|solo uso|ocasion|operativ[ao]s?|poco uso|seminuev)")


def plano(texto):
    """minúsculas y sin tildes: «MÁQUINA Recta» → «maquina recta»."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def clasificar(texto):
    """Lee el texto de un anuncio y dice qué máquina es. No inventa: lo que no dice queda vacío."""
    t = plano(texto)
    tipos = []
    for slug, patron in _TIPOS_RE:
        if patron.search(t) and slug not in tipos:
            tipos.append(slug)
    tipos = [s for s in tipos if s not in {_PADRE_DE[h] for h in tipos if h in _PADRE_DE}]
    marca = next((m for m, r in _MARCAS_RE if r.search(t)), "")
    if _RE_SEMI.search(t) or (_RE_USADA.search(t) and not _RE_REACOND.search(t)):
        estado = "usada"
    elif _RE_REACOND.search(t):
        estado = "reacondicionada"
    elif _RE_NUEVA.search(t):
        estado = "nueva"
    else:
        estado = ""
    compra = bool(_RE_COMPRA.search(t)) and not re.search(r"\b(vendo|se vende|remato|venta de maquinas|compra y venta)\b", t)
    return {"tipos": tipos, "marca": marca, "estado": estado, "compra": compra,
            "maquina": bool(tipos) or "maquina" in t, "insumo": bool(_RE_INSUMO.search(t)) and not tipos,
            "extranjero": bool(_RE_EXTRANJERO.search(t))}


def titulo_item(texto, c, nombres):
    """Título corto de la tarjeta. Si el anuncio empieza con «Buenos días» o «(oculto)», se arma con lo que se sabe:
    «Recta automática (corta hilo) Juki»."""
    from sitio.templatetags.chambatex import producto_venta
    limpio = re.sub(r"\(oculto\)|dato oculto", " ", str(texto or ""), flags=re.I)
    titulo = producto_venta(limpio)
    armado = " ".join(x for x in ((nombres.get(c["tipos"][0]) if c["tipos"] else ""), c["marca"]) if x)
    clave_tipo = [plano(nombres.get(t, "")).split(" ")[0] for t in c["tipos"]]
    dice_algo = titulo and (any(k and k in plano(titulo) for k in clave_tipo)
                            or (c["marca"] and c["marca"].lower() in plano(titulo)))
    if not armado:  # sin tipo ni marca: «Operativa comunicarse vía» no dice qué es → «Máquina en venta»
        return titulo if "maquin" in plano(titulo) else ""
    return titulo if dice_algo else armado


# --- Filas de la sección ------------------------------------------------------------------------------------------

@dataclass
class Item:
    """Una tarjeta de /maquinas/ (o de Telas e insumos)."""
    clave: str                      # «p12-3» (publicación 3 de la ficha 12), «m45» (MaquinaPerfil), «a88» (aviso)
    titulo: str
    url: str
    tipos: list = field(default_factory=list)
    marca: str = ""
    estado: str = ""
    precio: Decimal | None = None
    zona: str = ""
    zona_slug: str = ""
    foto: str = ""                  # URL lista para <img>
    fecha: datetime | None = None
    vendedor: str = "tienda"        # tienda | particular
    vendedor_nombre: str = ""
    tiene_whatsapp: bool = False
    aviso: object = None            # el Aviso, para los botones Mensaje / WhatsApp
    perfil: object = None
    texto: str = ""                 # para la búsqueda libre
    destacado: bool = False
    total_vendedor: int = 1


def _media(ruta):
    from sitio.templatetags.chambatex import media_url
    return media_url(ruta) if ruta else ""


def _fecha_enlace(e):
    iso = e.get("iso") or e.get("fecha")
    if isinstance(iso, datetime):
        return iso
    try:
        d = datetime.fromisoformat(str(iso)[:19])
        return timezone.make_aware(d) if timezone.is_naive(d) else d
    except (TypeError, ValueError):
        return None


def items_venta(categoria="maquina"):
    """Todo lo que está en venta en esa categoría (maquina | insumo), de las tres fuentes."""
    from avisos.models import Aviso
    from sitio.templatetags.chambatex import precio_venta, producto_venta

    from .models import MaquinaPerfil, Perfil, Tipo, q_reciente

    from .models import TipoMaquina
    nombres = dict(TipoMaquina.objects.values_list("slug", "nombre"))
    salida = []
    tiendas = (Perfil.objects.filter(tipo=Tipo.TIENDA, activo=True).filter(q_reciente())
               .select_related("zona").prefetch_related("rubros"))
    ahora = timezone.now()
    con_publicaciones, pks = set(), set()
    vistos = set()  # Percy 27-11-2026: un anuncio = una tarjeta, aunque lo hayan publicado en dos grupos o fichas
    for p in tiendas:
        pks.add(p.pk)
        zona, zslug = (p.zona.nombre, p.zona.slug) if p.zona_id else ("", "")
        destacado = bool(p.destacado_hasta and p.destacado_hasta > ahora)
        if p.dueno_id:
            continue  # las tiendas con dueño entran por sus máquinas declaradas (abajo) o, en insumos, como ficha
        filas, previos = [], []
        for i, e in enumerate(p.enlaces_vista):
            texto = e.get("texto") or ""
            if not (texto or e.get("img")):
                continue
            c = clasificar(texto)
            if c["extranjero"] or c["compra"]:
                continue  # los que buscan comprar salen en items_compra()
            # un vendedor de máquinas que escribe «operativa, buen estado» sigue vendiendo una máquina
            rubros = [r.slug for r in p.rubros.all()]
            vende_maquinas = not rubros or any("maquina" in r or "repuesto" in r for r in rubros)
            es_maquina = c["maquina"] or (vende_maquinas and not c["insumo"])
            if (categoria == "maquina") != es_maquina:
                continue
            precio = precio_venta(texto)
            # la misma publicación copiada (misma foto, enlace, o mismo título y precio en cualquier vendedor),
            # o el mismo vendedor que repite la misma máquina con otra foto
            if es_repetido(e, vistos) or (texto and mismo_vendedor_repite(texto, previos)):
                continue
            filas.append(Item(clave=f"p{p.pk}-{i}", titulo=titulo_item(texto, c, nombres) or ("Máquina en venta" if categoria == "maquina" else "En venta"),
                              url=f"{p.get_absolute_url()}#producto-{i + 1}", tipos=c["tipos"], marca=c["marca"],
                              estado=c["estado"], precio=precio, zona=zona, zona_slug=zslug, foto=_media(e.get("img")),
                              fecha=_fecha_enlace(e), vendedor="tienda", vendedor_nombre=p.nombre, perfil=p,
                              tiene_whatsapp=p.tiene_whatsapp, texto=plano(f"{texto} {zona}"), destacado=destacado))
        for f in filas:
            f.total_vendedor = len(filas)
        if filas:
            con_publicaciones.add(p.pk)
        salida.extend(filas)

    if categoria == "maquina":
        # tiendas con dueño, o importadas sin publicaciones con texto: entran por las máquinas que declararon
        for m in (MaquinaPerfil.objects.filter(perfil_id__in=pks - con_publicaciones)
                  .select_related("perfil__zona", "tipo")):
            p = m.perfil
            salida.append(Item(clave=f"m{m.pk}", titulo=" ".join(x for x in (m.tipo.nombre, m.marca) if x), url=p.get_absolute_url(),
                               tipos=[m.tipo.slug], marca=m.marca, estado=m.estado, zona=p.zona.nombre if p.zona_id else "",
                               zona_slug=p.zona.slug if p.zona_id else "", foto=_media(p.avatar.name) if p.avatar else "",
                               fecha=p.actualizado, vendedor="tienda", vendedor_nombre=p.nombre, perfil=p,
                               tiene_whatsapp=True, texto=plano(f"{m.tipo.nombre} {m.marca} {p.nombre}"),
                               destacado=bool(p.destacado_hasta and p.destacado_hasta > ahora)))

    for a in (Aviso.vigentes().filter(tipo=Aviso.Tipo.VENTA, categoria=categoria)
              .select_related("zona", "tipo_maquina", "rubro", "autor", "perfil")):
        salida.append(_item_aviso(a))
    return salida


def items_compra(categoria="maquina"):
    """Quienes buscan comprar: avisos «Busco comprar» y publicaciones importadas que piden una máquina."""
    from avisos.models import Aviso

    from .models import Perfil, Tipo, q_reciente

    salida = [_item_aviso(a) for a in (Aviso.vigentes().filter(tipo=Aviso.Tipo.COMPRA, categoria=categoria)
                                       .select_related("zona", "tipo_maquina", "rubro", "autor", "perfil"))]
    if categoria != "maquina":
        return salida
    for p in (Perfil.objects.filter(tipo=Tipo.TIENDA, activo=True, dueno__isnull=True).filter(q_reciente()).select_related("zona")):
        for i, e in enumerate(p.enlaces_vista):
            texto = e.get("texto") or ""
            c = clasificar(texto)
            if not c["compra"] or c["extranjero"]:
                continue
            salida.append(Item(clave=f"p{p.pk}-{i}", titulo=_resumen_compra(texto), url=f"{p.get_absolute_url()}#producto-{i + 1}",
                               tipos=c["tipos"], marca=c["marca"], estado=c["estado"],
                               zona=p.zona.nombre if p.zona_id else "", zona_slug=p.zona.slug if p.zona_id else "",
                               fecha=_fecha_enlace(e), vendedor="particular", vendedor_nombre="", perfil=p,
                               tiene_whatsapp=p.tiene_whatsapp, texto=plano(texto)))
    return salida


def es_repetido(e, vistos):
    """¿Ya salió esta publicación? Misma foto, mismo enlace de origen o mismo título y precio = el mismo anuncio
    (Percy 27-11-2026: «no puede haber 2 publicaciones en un mismo anuncio»). Anota sus llaves en `vistos`."""
    from sitio.templatetags.chambatex import precio_venta, producto_venta
    texto = e.get("texto") or ""
    llaves = set()
    if e.get("img"):
        llaves.add(("img", e["img"]))
    if e.get("url"):
        llaves.add(("url", e["url"].split("?")[0].rstrip("/")))
    if texto:
        llaves.add(("txt", plano(producto_venta(texto) or texto), precio_venta(texto)))
    repetido = bool(llaves & vistos)
    vistos |= llaves
    return repetido


_VACIAS = {"vendo", "venta", "se", "vende", "maquina", "maquinas", "la", "el", "de", "del", "en", "mi", "una", "un", "y",
           "con", "a", "x", "por", "oculto", "dato", "industrial", "remato", "ocasion", "precio", "soles", "s"}


def _palabras(texto):
    return {p for p in re.findall(r"[a-z0-9]+", plano(texto)) if p not in _VACIAS and len(p) > 1}


def mismo_vendedor_repite(texto, previos):
    """Mismo vendedor que vuelve a publicar la misma máquina con otra foto y el texto apenas cambiado
    («Vendo máquina remalladora Pegasus…» y «Vendo remalladora Pegasus…» a los 10 minutos). Es repetido si el texto
    es casi igual, o si es el mismo tipo y la misma marca sin precios distintos. `previos` es la lista del vendedor
    (la más nueva primero, así queda la publicación más reciente)."""
    from sitio.templatetags.chambatex import precio_venta
    c, pal, precio = clasificar(texto), _palabras(texto), precio_venta(texto)
    for p_pal, p_tipos, p_marca, p_precio in previos:
        union = pal | p_pal
        casi_igual = union and len(pal & p_pal) / len(union) >= 0.6
        misma_maquina = (c["tipos"] and c["tipos"][:1] == p_tipos[:1] and c["marca"] and c["marca"] == p_marca
                         and (precio is None or p_precio is None or precio == p_precio))
        if casi_igual or misma_maquina:
            return True
    previos.append((pal, c["tipos"], c["marca"], precio))
    return False


def _resumen_compra(texto):
    t = re.sub(r"\s+", " ", str(texto or "")).strip()
    return (t[:80].rsplit(" ", 1)[0] + "…") if len(t) > 80 else t


def _item_aviso(a):
    from django.urls import reverse
    es_maquina = a.categoria == a.Categoria.MAQUINA
    tipos = [a.tipo_maquina.slug] if es_maquina and a.tipo_maquina_id else []
    vendedor = "tienda" if (a.perfil_id and a.perfil.tipo == "tienda") else "particular"
    return Item(clave=f"a{a.pk}", titulo=a.titulo, url=reverse("avisos:detalle", args=[a.pk]), tipos=tipos, marca=a.marca,
                estado=a.estado_item, precio=a.precio, zona=a.zona.nombre if a.zona_id else "",
                zona_slug=a.zona.slug if a.zona_id else "", foto=a.imagen.url if a.imagen else _media(a.foto),
                fecha=a.creado, vendedor=vendedor, vendedor_nombre=(a.perfil.nombre if a.perfil_id else a.autor.primer_nombre if a.autor_id else ""),
                aviso=a, perfil=a.perfil, tiene_whatsapp=True, texto=plano(f"{a.titulo} {a.detalle} {a.marca} {a.que_es}"),
                destacado=a.destacado)


# --- Filtros ------------------------------------------------------------------------------------------------------

PRECIOS = [("hasta-500", "Hasta S/ 500", 0, 500), ("500-1500", "S/ 500 a 1,500", 500, 1500),
           ("1500-3000", "S/ 1,500 a 3,000", 1500, 3000), ("mas-3000", "Más de S/ 3,000", 3000, None)]
ESTADOS = [("nueva", "Nueva"), ("usada", "Usada"), ("reacondicionada", "Reacondicionada")]
VENDEDORES = [("tienda", "Tienda o vendedor"), ("particular", "Persona (vende la suya)")]
ORDENES = [("recientes", "Más recientes"), ("precio-asc", "Menor precio"), ("precio-desc", "Mayor precio")]


class FiltroMaquinas:
    """Filtros de /maquinas/ con conteos que respetan los demás filtros elegidos (como en Talleres)."""
    CLAVES = ("tipo", "marca", "estado", "zona", "precio", "vendedor")

    def __init__(self, get, items):
        from .models import TipoMaquina, Zona
        self.get = get
        self.q = plano(get.get("q", ""))[:80]
        self.orden = get.get("orden") if get.get("orden") in dict(ORDENES) else "recientes"
        self.valores = {c: [v for v in get.getlist(c) if v] for c in self.CLAVES}
        tipos = list(TipoMaquina.objects.filter(activo=True).select_related("padre"))
        self.tipos = {t.slug: t for t in tipos}
        self.hijos = {}
        for t in tipos:
            if t.padre_id:
                self.hijos.setdefault(t.padre.slug, set()).add(t.slug)
        self.zonas = dict(Zona.objects.filter(activo=True).values_list("slug", "nombre"))
        self.todos = items
        self.resultados = self._ordenar([i for i in items if self._pasa(i)])

    # un tipo padre («recta») incluye a sus hijos («recta-automatica»…) y los anuncios que solo dicen «recta»
    def _tipos_de(self, slugs):
        salida = set()
        for s in slugs:
            salida.add(s)
            salida |= self.hijos.get(s, set())
        return salida

    def _pasa(self, i, sin=None):
        v = self.valores
        if self.q and not all(p in i.texto for p in self.q.split() if len(p) >= 2):
            return False
        if sin != "tipo" and v["tipo"] and not (set(i.tipos) & self._tipos_de(v["tipo"])):
            return False
        if sin != "marca" and v["marca"] and i.marca.lower() not in {m.lower() for m in v["marca"]}:
            return False
        if sin != "estado" and v["estado"] and i.estado not in v["estado"]:
            return False
        if sin != "zona" and v["zona"] and i.zona_slug not in v["zona"]:
            return False
        if sin != "vendedor" and v["vendedor"] and i.vendedor not in v["vendedor"]:
            return False
        if sin != "precio" and v["precio"]:
            rango = next((r for r in PRECIOS if r[0] == v["precio"][0]), None)
            if rango and (i.precio is None or i.precio < rango[2] or (rango[3] is not None and i.precio > rango[3])):
                return False
        return True

    def _ordenar(self, lista):
        if self.orden == "precio-asc":
            return sorted(lista, key=lambda i: (i.precio is None, i.precio or 0))
        if self.orden == "precio-desc":
            return sorted(lista, key=lambda i: (i.precio is None, -(i.precio or 0)))
        lejos = timezone.make_aware(datetime(2000, 1, 1))
        # destacados primero; luego los que dicen precio y foto (dicen más), luego lo más nuevo
        return sorted(lista, key=lambda i: (not i.destacado, i.fecha is None, -(i.fecha or lejos).timestamp()))

    def _contar(self, clave, valor_de):
        base = [i for i in self.todos if self._pasa(i, sin=clave)]
        cuentas = {}
        for i in base:
            for v in valor_de(i):
                if v:
                    cuentas[v] = cuentas.get(v, 0) + 1
        return cuentas

    def grupos(self):
        """Para el panel de filtros y las pastillas rápidas: [{clave, titulo, multiple, opciones:[{valor, etiqueta, n, activa, nivel}]}]."""
        v = self.valores
        g = []
        # tipo: padres con sus hijos debajo; un padre cuenta también lo de sus hijos
        directos = self._contar("tipo", lambda i: i.tipos)
        opciones = []
        padres = [t for t in self.tipos.values() if not t.padre_id]
        for t in sorted(padres, key=lambda t: (t.orden, t.nombre)):
            hijos = sorted((self.tipos[h] for h in self.hijos.get(t.slug, ())), key=lambda h: (h.orden, h.nombre))
            n = sum(1 for i in self.todos if self._pasa(i, sin="tipo") and set(i.tipos) & self._tipos_de([t.slug]))
            opciones.append({"valor": t.slug, "etiqueta": t.nombre, "n": n, "activa": t.slug in v["tipo"], "nivel": 0})
            for h in hijos:
                opciones.append({"valor": h.slug, "etiqueta": h.nombre, "n": directos.get(h.slug, 0),
                                 "activa": h.slug in v["tipo"], "nivel": 1})
        g.append({"clave": "tipo", "titulo": "Tipo de máquina", "multiple": True, "opciones": opciones})
        marcas = self._contar("marca", lambda i: [i.marca])
        g.append({"clave": "marca", "titulo": "Marca", "multiple": True, "opciones": [
            {"valor": m, "etiqueta": m, "n": n, "activa": m.lower() in {x.lower() for x in v["marca"]}, "nivel": 0}
            for m, n in sorted(marcas.items(), key=lambda x: (-x[1], x[0]))]})
        estados = self._contar("estado", lambda i: [i.estado])
        g.append({"clave": "estado", "titulo": "Estado", "multiple": True, "opciones": [
            {"valor": s, "etiqueta": e, "n": estados.get(s, 0), "activa": s in v["estado"], "nivel": 0} for s, e in ESTADOS]})
        precios = self._contar("precio", lambda i: [r[0] for r in PRECIOS if i.precio is not None and i.precio >= r[2]
                                                    and (r[3] is None or i.precio <= r[3])])
        g.append({"clave": "precio", "titulo": "Precio", "multiple": False, "neutro": "Cualquier precio", "opciones": [
            {"valor": s, "etiqueta": e, "n": precios.get(s, 0), "activa": s in v["precio"], "nivel": 0} for s, e, _, _ in PRECIOS]})
        zonas = self._contar("zona", lambda i: [i.zona_slug])
        g.append({"clave": "zona", "titulo": "Zona", "multiple": True, "opciones": [
            {"valor": s, "etiqueta": self.zonas.get(s, s), "n": n, "activa": s in v["zona"], "nivel": 0}
            for s, n in sorted(zonas.items(), key=lambda x: (-x[1], self.zonas.get(x[0], x[0])))]})
        vend = self._contar("vendedor", lambda i: [i.vendedor])
        g.append({"clave": "vendedor", "titulo": "Quién vende", "multiple": True, "opciones": [
            {"valor": s, "etiqueta": e, "n": vend.get(s, 0), "activa": s in v["vendedor"], "nivel": 0} for s, e in VENDEDORES]})
        return g

    def chips(self, grupos):
        return [{"clave": g["clave"], "valor": o["valor"], "texto": o["etiqueta"]}
                for g in grupos for o in g["opciones"] if o["activa"]]

    def rapidos(self, grupos):
        """Pastillas a la vista: los tipos principales con más máquinas + Usada/Nueva (lo que más se pregunta)."""
        tipo = next(g for g in grupos if g["clave"] == "tipo")
        top = sorted((o for o in tipo["opciones"] if o["nivel"] == 0 and (o["n"] or o["activa"])), key=lambda o: -o["n"])[:6]
        estado = next(g for g in grupos if g["clave"] == "estado")
        return [{"clave": "tipo", **o} for o in top] + [{"clave": "estado", **o} for o in estado["opciones"][:2] if o["n"] or o["activa"]]

    @property
    def hay_filtros(self):
        return bool(self.q or any(self.valores.values()))
