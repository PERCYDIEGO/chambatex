"""Sección Máquinas (Percy 27-11-2026): cada máquina en venta es su propia tarjeta, con filtros por tipo, marca,
estado, zona y precio. Son ANUNCIOS DE VENTA de vendedores (Percy 06-12-2026: «las máquinas en directorio son de venta,
no son de talleres registrados»), registrados o no:
  1. publicaciones de vendedores importados (tiendas sin reclamar, sin nombre visible) y de fichas con dueño;
  2. máquinas que el taller o tienda marcó como «en venta» en Mi ficha (MaquinaPerfil);
  3. avisos «Vendo» (Aviso tipo venta: publicados en ChambaTex o importados).
Los que BUSCAN comprar salen aparte (avisos «Busco comprar» y publicaciones que piden una máquina).
Se filtra en Python, sin consultas por tarjeta."""
import difflib
import hashlib
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.utils import timezone

# --- Clasificador de textos de anuncios -------------------------------------------------------------------------

MARCAS = ["Juki", "Brother", "Siruba", "Jack", "Typical", "Kingter", "Yamata", "Singer", "Pegasus", "Kansai",
          "Zoje", "Gemsy", "Sunstar", "Mitsubishi", "Union Special", "Golden Wheel", "Feiyue", "Willcox", "Yamato",
          "Consew", "Janome", "Pfaff", "Durkopp", "Highlead", "Bruce", "Maqi", "Global", "Texi", "Sewmaq", "Kingtex",
          "Cobalt", "New Star", "Ricoma", "Tajima", "Happy", "Zusun", "Jontex", "Maquicent"]
# Claude 28-11-2026: también como lo escribe la gente («juky», «siruva», «sun star»)
_ALIAS = {"Sunstar": r"sun\s*star", "Union Special": r"union\s*special", "Golden Wheel": r"golden\s*wheel",
          "Kingtex": r"king\s*tex", "Juki": r"juk[iy]", "Siruba": r"sir[uo][bv]a", "Brother": r"broth?er",
          "Kansai": r"kansai|kanzai", "Pegasus": r"pegas[uo]s?", "New Star": r"new\s*star"}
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
    ("remalladora", r"remall|overl?o[ck]+|owerlock|filetead"),
    ("atracadora", r"atracad"),
    ("ojaladora", r"ojalad"),
    ("botonera", r"botoner"),
    ("pretinadora", r"pretin"),
    ("bordadora", r"bordador"),
    ("cortadora-circular", r"cortadora.{0,20}(circular|disco)"),
    ("cortadora-vertical", r"cortadora|\bpulgadas\b"),
    ("plancha-industrial", r"plancha|mesa vaporizadora"),
    ("estampadora", r"estampad|sublimad|transfer"),
    ("recta-automatica", r"(recta|plana)\w*.{0,40}(automat|corta ?hilos?|computarizad)|(automat|computarizad)\w*.{0,20}(recta|plana)|"
                         # Percy 09-12-2026 («¿100 % seguro?»): modelos que solo vienen automáticos
                         r"\bjack\b.{0,25}\b(a[2-7]|a[2-7]s|f[45]|e4|h[35]|k[45]|c[45])\b|\bddl ?-?(9000|8000 ?a|900)|"
                         r"\bs ?-?7[23]00|\bdl ?-?7[23]00|\bgc ?-?69[01]0 ?-?d"),
    ("recta-electronica", r"(recta|plana)\w*.{0,60}(electronic|ahorrad|servo|motor directo|direct drive|silencios)"),
    ("recta-mecanica", r"(recta|plana)\w*.{0,40}(mecanic|embrague|clutch)"),
    ("recta", r"\brectas?\b|\bplanas?\b|\b(1|una) aguja\b|\bddl ?-?\d{3,4}|\bdl ?-?7[02]00|\bjk ?-?8558|\bs ?-?7[23]00\b"),
]
_TIPOS_RE = [(s, re.compile(p)) for s, p in _TIPOS_RE]
# copiadas de hipertex-avisos/maquinas_valoracion.py (RE_AUTO / RE_MECA) para que ChambaTex y Hipertex cuenten igual
_RE_AUTO_TXT = re.compile(r"automatic|electronic|computarizad|digital|programable|mecatronic|direct ?drive|"
                          r"cort[ae]s? ?hilos?|cortador(a)? de hilo|remate automatico|levanta(prensa| prensa)\w* automatic|"
                          r"motor (incorporado|integrado|directo)|pantalla|panel tactil|"
                          r"\bddl ?-?(9000|8000|7000|900)\b|\bdl ?-?7[02]00|\bjack ?a ?([2-9]|1[0-2])\b|\bjack ?f[45]\b|\bs ?-?7[23]00")
_RE_MECA_TXT = re.compile(r"mecanic|embrague|clutch|motor normal|tradicional|a pedal|de pedal|\bddl ?-?(8700|5550)\b|\b8558\b")
# dónde empieza el texto fijo del vendedor (su catálogo), ya en minúsculas y sin tildes: ver _sin_catalogo()
_RE_CATALOGO = re.compile(r"compra y venta|compramos y vendemos|venta y compra|venta de maquinas|todo tipo de maquinas?|"
                          r"todas las marcas|tambien (tenemos|vendemos|contamos|reparamos|compramos)|contamos con|"
                          r"tenemos (stock|variedad|todo|de todo|todas?)|servicio tecnico|reparacion y mantenimiento|"
                          r"mantenimiento y reparacion|ofrecemos|trabajamos (con|todas)|visitanos|visitenos")
# si un texto nombra un subtipo, no se agrega también su padre genérico
_PADRE_DE = {"recta-automatica": "recta", "recta-electronica": "recta", "recta-mecanica": "recta",
             "remalladora-3-hilos": "remalladora", "remalladora-4-hilos": "remalladora", "remalladora-5-hilos": "remalladora",
             "cortadora-circular": "cortadora", "cortadora-vertical": "cortadora"}

_RE_COMPRA = re.compile(r"\b(busco|compro|necesito comprar|quiero comprar|alguien que (tenga|venda)|quien (tenga|venda))\b")
_RE_VENTA = re.compile(r"\b(vendo|se vende|remato|venta de|en venta|liquido|ocasion|oferta)\b")
_RE_NO_VENTA = re.compile(r"\b(rifa|rifo|sorteo|sorteamos|papelitos?|tickets?|numeros? de la suerte)\b")
_RE_EXTRANJERO = re.compile(r"\b(antioquia|colombia|bogota|medellin|itagui|cali|ecuador|guayaquil|bolivia|venezuela|chile)\b")
_RE_NUEVA = re.compile(r"\b(nuev[ao]s?|en caja|sellad[ao]|de paquete)\b")
_RE_SEMI = re.compile(r"\bsemi ?nuev")
_RE_REACOND = re.compile(r"reacondicion|repotenci|restaurad|reparad[ao]s?\b|overhaul")
_RE_USADA = re.compile(r"\b(usad[ao]s?|segunda|buen uso|de uso|solo uso|ocasion|operativ[ao]s?|poco uso|seminuev)")


def plano(texto):
    """minúsculas y sin tildes: «MÁQUINA Recta» → «maquina recta»."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


PRECIO_MIN_MAQUINA = 100


def _sin_catalogo(t):
    """Claude 01-12-2026 (Percy: «es una remalladora y sale en recta automática»). Muchos vendedores pegan debajo de
    cada anuncio su texto de siempre: «Compra y venta de máquinas de coser Remalladora, Recubridora, recta, ojaladora…
    todas las marcas». Esa lista es su negocio, no la máquina del anuncio. Si lo de antes del catálogo ya nombra una
    máquina, los tipos salen solo de ahí."""
    m = _RE_CATALOGO.search(t)
    if not m or m.start() == 0:
        return t
    cabeza = t[:m.start()]
    # «MÁQUINA JUKI … INDUSTRIAL - SEMI INDUSTRIAL - DOMÉSTICA»: no nombra una máquina, es la tienda entera
    ignorar = {"repuestos-y-motores"} | ({"familiar"} if "industrial" in cabeza else set())
    return cabeza if any(p.search(cabeza) for s, p in _TIPOS_RE if s not in ignorar) else t


def clasificar(texto):
    """Lee el texto de un anuncio y dice qué máquina es. No inventa: lo que no dice queda vacío."""
    t = plano(texto)
    t_tipos = _sin_catalogo(t)
    tipos, donde = [], {}
    for slug, patron in _TIPOS_RE:
        m = patron.search(t_tipos)
        if m and slug not in tipos:
            tipos.append(slug)
            donde[slug] = m.start()
    tipos = [s for s in tipos if s not in {_PADRE_DE[h] for h in tipos if h in _PADRE_DE}]
    # Percy 09-12-2026 («tengo 62 Juki automáticas en Hipertex»): misma regla que Hipertex (maquinas_valoracion.clase_de):
    # si el anuncio es de una recta y en cualquier parte dice automática/electrónica/digital/motor incorporado/corta hilo…
    # (o nombra un modelo automático) es automática, salvo que también diga mecánica.
    solo_rectas = tipos and all(x.startswith("recta") or x == "repuestos-y-motores" for x in tipos)
    if solo_rectas and "recta-automatica" not in tipos and _RE_AUTO_TXT.search(t_tipos) and not _RE_MECA_TXT.search(t_tipos):
        tipos = ["recta-automatica" if x.startswith("recta") else x for x in tipos]
        donde.setdefault("recta-automatica", 0)
    # Percy 09-12-2026: «o es mecánica o es automática, pero en el grupo de rectas». La electrónica/ahorradora va con
    # las automáticas y la recta que no dice nada es mecánica (antes quedaba como «Recta» suelta: 114 de 156).
    tipos = ["recta-automatica" if s == "recta-electronica" else "recta-mecanica" if s == "recta" else s for s in tipos]
    donde.setdefault("recta-automatica", donde.get("recta-electronica", 0))
    donde.setdefault("recta-mecanica", donde.get("recta", 0))
    tipos = list(dict.fromkeys(tipos))
    # Claude 29-11-2026: «RECTA AUTOMATICA JUKI … Mellicera» es una recta; manda la máquina que nombra primero
    # (el título del anuncio). Con empate queda el orden de _TIPOS_RE (el más específico primero).
    tipos.sort(key=lambda s: donde[s])
    # Claude 28-11-2026 (council UX): «Recubridora Siruba con motor servo» es la máquina entera, no un repuesto.
    # Solo queda en Repuestos si lo dice de verdad («repuesto», «piezas», «prensatelas») o si no nombra otra máquina.
    if ("repuestos-y-motores" in tipos and len(tipos) > 1 and not re.search(r"\b(repuestos?|piezas?|prensatelas?)\b", t)
            and not re.search(r"^(vendo |venta de |se vende |remato )?(un |el |los |mi )?motor", t)):
        tipos.remove("repuestos-y-motores")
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


def tipos_principales(tipos):
    """Claude 01-12-2026 (Percy: «Vendo remalladora siruba514 y recta Gensy» salía en Recta). Un anuncio en venta entra
    en los filtros solo por su máquina principal (la que nombra primero, la misma del título de la tarjeta). Si además
    dice «repuesto» o «piezas», también queda en Repuestos."""
    principal = next((s for s in tipos if s != "repuestos-y-motores"), None)
    if principal is None:
        return list(tipos)
    return [principal] + (["repuestos-y-motores"] if "repuestos-y-motores" in tipos else [])


def titulo_item(texto, c, nombres):
    """Título corto de la tarjeta. Claude 28-11-2026: si se sabe qué máquina es, el título lo dice siempre igual
    («Recta Cobalt», «Remalladora 4 hilos (mellicera) Pegasus») para comparar de un vistazo; la frase del anuncio
    va debajo (frase_item). Sin tipo ni marca queda la frase del anuncio."""
    principal = next((s for s in c["tipos"] if s != "repuestos-y-motores"), c["tipos"][0] if c["tipos"] else "")
    tipo = nombres.get(principal, "").split(" (")[0] if principal else ""  # «Remalladora 4 hilos», sin el paréntesis
    if principal == "recta-mecanica" and not re.search(r"mecanic|embrague|clutch", plano(texto)):
        tipo = "Recta"  # Percy 09-12-2026: se filtra como mecánica, pero el título no afirma lo que el anuncio no dice
    if principal == "recta-automatica" and not dict(_TIPOS_RE)["recta-automatica"].search(plano(texto)):
        tipo = "Recta electrónica"  # council UX: «motor servo/ahorradora» se filtra con las automáticas, pero no corta hilo
    armado = " ".join(x for x in (tipo, c["marca"]) if x)
    if armado:
        return armado
    frase = frase_item(texto)
    return frase if "maquin" in plano(frase) else ""  # «Operativa comunicarse vía» no dice qué es


def frase_item(texto):
    """La frase con que el vendedor nombra su máquina: «Máquina plana cobalt pesada de 1/4 motor hoshing»."""
    from sitio.templatetags.chambatex import producto_venta
    return producto_venta(re.sub(r"\(oculto\)|dato oculto|\[celular oculto[^\]]*\]", " ", str(texto or ""), flags=re.I))


# --- Filas de la sección ------------------------------------------------------------------------------------------

@dataclass
class Item:
    """Una tarjeta de /maquinas/ (o de Telas e insumos)."""
    clave: str                      # «p12-3» (publicación 3 de la ficha 12), «m45» (MaquinaPerfil), «a88» (aviso)
    titulo: str
    url: str
    slug: str = ""                  # slug para la página de detalle (m{pk}-{hash} o {pk}-{hash})
    tipos: list = field(default_factory=list)
    marca: str = ""
    estado: str = ""
    rubro: object = None           # Rubro para filtros (telas, hilos, avíos...)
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
    # Claude 28-11-2026: tarjeta con contacto directo y página de detalle propia
    detalle: str = ""               # la frase del anuncio, debajo del título
    texto_completo: str = ""        # el anuncio entero (sin celulares) para la página de detalle
    url_publicacion: str = ""       # la publicación original (Facebook, TikTok…): contacto si no dejó número
    sobre: str = ""                 # lo que va en el WhatsApp: «Hola, vi tu anuncio de …»

    @property
    def completo(self):
        """Cuánto dice el anuncio: foto + precio + marca/estado. Ordena dentro del mismo día."""
        return bool(self.foto) + bool(self.precio) + bool(self.marca or self.estado)

    @property
    def cuando(self):
        """«hoy», «ayer», «hace 3 días» o «26 nov»: corto, para la tarjeta."""
        if not self.fecha:
            return ""
        f = timezone.localtime(self.fecha) if timezone.is_aware(self.fecha) else self.fecha
        dias = (timezone.localdate() - f.date()).days
        if dias <= 0:
            return "hoy"
        if dias == 1:
            return "ayer"
        if dias < 7:
            return f"hace {dias} días"
        return f"{f.day} {'ene feb mar abr may jun jul ago set oct nov dic'.split()[f.month - 1]}"

    @property
    def contacto(self):
        """La mejor forma de escribirle: aviso (Mensajes/WhatsApp) · whatsapp · facebook · publicacion · ficha."""
        if self.aviso is not None:
            return "aviso"
        if self.perfil is not None and self.tiene_whatsapp:
            return "whatsapp"
        if self.url_publicacion:
            return "publicacion"
        if self.perfil is not None and getattr(self.perfil, "tiene_facebook", False):
            return "facebook"
        return "ficha"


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


_MEMO = {}
_MEMO_SEG = 0 if "test" in sys.argv else 20


def _memo(fn):
    """Claude 28-11-2026: la página de Máquinas pedía la lista entera 2-3 veces por visita (pestañas, conteos, filtros).
    Se guarda 20 s en el proceso; las pruebas no la guardan (crean datos y piden la página al instante)."""
    def envuelta(categoria="maquina"):
        if not _MEMO_SEG:
            return fn(categoria)
        clave, ahora = (fn.__name__, categoria), time.monotonic()
        hit = _MEMO.get(clave)
        if hit and ahora - hit[0] < _MEMO_SEG:
            return list(hit[1])
        valor = fn(categoria)
        _MEMO[clave] = (ahora, valor)
        return list(valor)
    envuelta.__name__, envuelta.__doc__ = fn.__name__, fn.__doc__
    return envuelta


def slug_publicacion(pk, e):
    """Dirección estable de una publicación importada: «12-a1b2c3d4» (ficha 12 + huella de su foto o texto). No usa la
    posición en la lista, que cambia cuando llegan anuncios nuevos."""
    base = f"{e.get('img') or ''}|{e.get('url') or ''}|{str(e.get('texto') or '')[:300]}|{e.get('fecha') or ''}"
    return f"{pk}-{hashlib.md5(str(base).encode('utf8')).hexdigest()[:8]}"


def buscar_item(slug):
    """La máquina de /maquinas/ver/<slug>/ entre las que están en venta o buscan comprar. (item, 'venta'|'compra')"""
    # El slug puede ser: m{pk}-{hash} (MaquinaPerfil) o {pk}-{hash} (publicación importada/aviso)
    base_url = f"/maquinas/ver/{slug}/"
    for ver, lista in (("venta", items_venta("maquina")), ("compra", items_compra("maquina"))):
        for i in lista:
            if i.url == base_url:
                return i, ver
            # Búsqueda por clave para MaquinaPerfil (clave empieza con 'm')
            if hasattr(i, 'clave') and i.clave:
                if slug.startswith(i.clave.split('-')[0] + '-'):
                    return i, ver
    return None, None


@_memo
def items_venta(categoria="maquina"):
    """Todo lo que está en venta en esa categoría (maquina | insumo): vendedores importados y con cuenta."""
    from avisos.models import Aviso
    from sitio.templatetags.chambatex import precio_venta, producto_venta

    from django.db.models import Q

    from .models import MaquinaPerfil, Perfil, Tipo, q_reciente

    from .models import TipoMaquina
    nombres = dict(TipoMaquina.objects.values_list("slug", "nombre"))
    salida = []
    perfiles = (Perfil.objects.filter(activo=True).filter(Q(dueno__isnull=False) | Q(tipo=Tipo.TIENDA))
                .filter(q_reciente())
                .select_related("zona").prefetch_related("rubros"))
    ahora = timezone.now()
    con_publicaciones = set()
    vistos = set()  # Percy 27-11-2026: un anuncio = una tarjeta, aunque lo hayan publicado en dos grupos o fichas
    for p in perfiles:
        zona, zslug = (p.zona.nombre, p.zona.slug) if p.zona_id else ("", "")
        destacado = bool(p.destacado_hasta and p.destacado_hasta > ahora)
        filas, previos = [], []
        for i, e in enumerate(p.enlaces_vista):
            texto = e.get("texto") or ""
            if not (texto or e.get("img")):
                continue
            c = clasificar(texto)
            if c["extranjero"] or c["compra"] or _RE_NO_VENTA.search(plano(texto)):
                continue  # los que buscan comprar salen en items_compra(); rifas y sorteos no son ventas
            # un vendedor de máquinas que escribe «operativa, buen estado» sigue vendiendo una máquina
            rubros = [r.slug for r in p.rubros.all()]
            vende_maquinas = not rubros or any("maquina" in r or "repuesto" in r for r in rubros)
            es_maquina = c["maquina"] or (vende_maquinas and not c["insumo"])
            if (categoria == "maquina") != es_maquina:
                continue
            if categoria == "maquina" and not e.get("img"):
                continue
            precio = precio_venta(texto)
            # Claude 01-12-2026: «REMALLADORA JUKI S/29», «MÁQUINA … S/1»: precio gancho de Marketplace, no el real.
            # Una máquina entera no baja de S/ 100; un repuesto sí puede.
            if (precio is not None and precio < PRECIO_MIN_MAQUINA and categoria == "maquina"
                    and set(c["tipos"]) - {"repuestos-y-motores"}):
                precio = None
            # la misma publicación copiada (misma foto, enlace, o mismo título y precio en cualquier vendedor),
            # o el mismo vendedor que repite la misma máquina con otra foto
            if es_repetido(e, vistos) or (texto and mismo_vendedor_repite(texto, previos)):
                continue
            titulo = titulo_item(texto, c, nombres) or ("Máquina en venta" if categoria == "maquina" else "En venta")
            frase = frase_item(texto)
            # Claude 28-11-2026: las máquinas tienen su página (/maquinas/ver/…); los insumos siguen en la ficha
            url = (f"/maquinas/ver/{slug_publicacion(p.pk, e)}/" if categoria == "maquina"
                   else f"{p.get_absolute_url()}#producto-{i + 1}")
            # Percy 06-12-2026: para insumos, inferir rubro del texto (para que los mosaicos de filtros funcionen)
            rubro_insumo = rubro_del_texto(texto, categoria) if categoria == "insumo" else None
            filas.append(Item(clave=f"p{p.pk}-{i}", titulo=titulo, url=url, tipos=tipos_principales(c["tipos"]), marca=c["marca"],
                              estado=c["estado"], precio=precio, zona=zona, zona_slug=zslug, foto=_media(e.get("img")),
                              fecha=_fecha_enlace(e), vendedor="tienda", vendedor_nombre=p.nombre if p.dueno_id else "",
                              perfil=p,
                              tiene_whatsapp=p.tiene_whatsapp, texto=plano(f"{texto} {zona} {' '.join(c['tipos'])}"),
                              destacado=bool(destacado and e.get("img")), detalle=frase if plano(frase) != plano(titulo) else "",
                              texto_completo=texto, url_publicacion=e.get("url") or "", sobre=producto_venta(texto),
                              rubro=rubro_insumo))
        for f in filas:
            f.total_vendedor = len(filas)
        if filas:
            con_publicaciones.add(p.pk)
        salida.extend(filas)

    if categoria == "maquina":
        # talleres y tiendas con cuenta: entran por las máquinas que marcaron EN VENTA en Mi ficha
        for m in (MaquinaPerfil.objects.filter(en_venta=True, foto__gt="", perfil__activo=True)
                  .exclude(perfil_id__in=con_publicaciones)
                  .select_related("perfil__zona", "tipo")):
            p = m.perfil
            # Generar slug único para esta máquina: m{pk}-{hash}
            slug = f"m{m.pk}-{hashlib.md5(f'{m.tipo.slug}|{m.marca}|{p.slug}|{m.estado}'.encode()).hexdigest()[:8]}"
            salida.append(Item(clave=f"m{m.pk}", titulo=" ".join(x for x in (m.tipo.nombre, m.marca) if x),
                               url=f"/maquinas/ver/{slug}/",
                               tipos=[m.tipo.slug], marca=m.marca, estado=m.estado, precio=None,
                               zona=p.zona.nombre if p.zona_id else "", zona_slug=p.zona.slug if p.zona_id else "",
                               foto=_media(m.foto.name),
                               fecha=p.actualizado, vendedor="tienda", vendedor_nombre=p.nombre if p.dueno_id else "", perfil=p,
                               tiene_whatsapp=p.tiene_whatsapp,
                               texto=plano(f"{m.tipo.nombre} {m.marca} {p.nombre if p.dueno_id else ''}"),
                               destacado=False, slug=slug))  # Percy 14-12-2026: destacada solo con foto de la máquina; la tienda no tiene

    for a in (Aviso.vigentes().filter(tipo=Aviso.Tipo.VENTA, categoria=categoria)
              .select_related("zona", "tipo_maquina", "rubro", "autor", "perfil")):
        if categoria == "maquina" and not (a.imagen or a.foto):
            continue
        salida.append(_item_aviso(a))
    return salida


@_memo
def items_talleres(categoria="maquina"):
    """Percy 07-12-2026: «en máquinas que sea de los talleres, no de ventas; las ventas van en avisos». /maquinas/
    muestra las máquinas que los TALLERES REGISTRADOS en ChambaTex dicen tener (Mi ficha → Máquinas). Sirve para
    encontrar un taller que tenga la máquina que tu prenda necesita. Las ventas (importadas o propias) están en Avisos."""
    from .models import MaquinaPerfil, Tipo, q_registrado
    ahora = timezone.now()
    salida = []
    for m in (MaquinaPerfil.objects.filter(q_registrado("perfil__"), perfil__tipo=Tipo.TALLER, foto__gt="")
              .select_related("perfil__zona", "tipo").order_by("-perfil__actualizado", "pk")):
        p = m.perfil
        salida.append(Item(clave=f"m{m.pk}", titulo=" ".join(x for x in (m.tipo.nombre, m.marca) if x),
                           url=p.get_absolute_url(), tipos=[m.tipo.slug], marca=m.marca, estado=m.estado,
                           zona=p.zona.nombre if p.zona_id else "", zona_slug=p.zona.slug if p.zona_id else "",
                           foto=_media(m.foto.name),
                           fecha=p.actualizado, vendedor="taller", vendedor_nombre=p.nombre, perfil=p, tiene_whatsapp=p.tiene_whatsapp,
                           texto=plano(f"{m.tipo.nombre} {m.marca} {p.nombre}"),
                           detalle=f"{m.cantidad} en el taller" if m.cantidad > 1 else "",
                           # Percy 14-12-2026: «las máquinas del directorio solo se destacan si tienen foto cargada»
                           destacado=bool(m.foto and p.destacado_hasta and p.destacado_hasta > ahora)))
    return salida


@_memo
def items_compra(categoria="maquina"):
    """Quienes buscan comprar: avisos «Busco comprar» (registrados o importados) y publicaciones de tiendas."""
    from avisos.models import Aviso

    from .models import Perfil, Tipo, q_reciente

    salida = [_item_aviso(a) for a in (Aviso.vigentes().filter(tipo=Aviso.Tipo.COMPRA, categoria=categoria)
                                       .select_related("zona", "tipo_maquina", "rubro", "autor", "perfil"))]
    if categoria != "maquina":
        return salida
    for p in (Perfil.objects.filter(tipo=Tipo.TIENDA, activo=True).filter(q_reciente()).select_related("zona")):
        for i, e in enumerate(p.enlaces_vista):
            texto = e.get("texto") or ""
            c = clasificar(texto)
            if not c["compra"] or c["extranjero"]:
                continue
            salida.append(Item(clave=f"p{p.pk}-{i}", titulo=_resumen_compra(texto), url=f"/maquinas/ver/{slug_publicacion(p.pk, e)}/",
                               tipos=c["tipos"], marca=c["marca"], estado=c["estado"],
                               zona=p.zona.nombre if p.zona_id else "", zona_slug=p.zona.slug if p.zona_id else "",
                               fecha=_fecha_enlace(e), vendedor="particular", vendedor_nombre="", perfil=p,
                               tiene_whatsapp=p.tiene_whatsapp, texto=plano(f"{texto} {' '.join(c['tipos'])}"),
                               texto_completo=texto, url_publicacion=e.get("url") or ""))
    return salida


# --- FiltroInsumos (telas, hilos, avíos) ------------------------------------------------------------------------------

class FiltroInsumos:
    """Filtros de /insumos/ con conteos que respetan los demás filtros elegidos.
    Percy 27-11-2026: insumos se filtran por rubro, estado y zona (sin marca ni subtipos)."""
    CLAVES = ("rubro", "estado", "zona", "precio", "vendedor", "con")

    def __init__(self, get, items):
        from .models import Rubro, Zona
        self.get = get
        self.consulta = Consulta(get.get("q", ""))
        self.q = self.consulta.q
        self.orden = get.get("orden") if get.get("orden") in dict(ORDENES) else "recientes"
        self.orden_por_barata = self.consulta.barata and not get.get("orden")
        if self.orden_por_barata:
            self.orden = "precio-asc"
        self.valores = {c: [v for v in get.getlist(c) if v] for c in self.CLAVES}
        self.rubros = {r.slug: r for r in Rubro.objects.filter(nombre__in=["Telas", "Hilos", "Avíos", "Cierres", "Botones", "Etiquetas"])
                       if r.activo}
        self.zonas = dict(Zona.objects.filter(activo=True).values_list("slug", "nombre"))
        self.todos = items
        self.con_resto = True
        self.aviso_q = ""
        resultados = [i for i in items if self._pasa(i)]
        if not resultados and self.consulta.resto and not self.consulta.vacia:
            self.con_resto = False
            resultados = [i for i in items if self._pasa(i)]
            if resultados:
                self.aviso_q = " ".join(self.consulta.resto)
        self.resultados = self._ordenar(resultados)

    def _zonas_de(self, valores):
        salida = set()
        for v in valores:
            area = next((zs for a, _, zs in AREAS if a == v), None)
            salida |= area if area is not None else {v}
        return salida

    def _pasa(self, i, sin=None):
        v = self.valores
        if sin != "rubro" and v["rubro"]:
            if i.rubro and i.rubro.slug not in v["rubro"]:
                return False
            elif not i.rubro and "insumo" not in i.texto.lower():
                return False
        if sin != "estado" and v["estado"] and i.estado not in v["estado"]:
            return False
        if sin != "zona" and v["zona"] and i.zona_slug not in self._zonas_de(v["zona"]):
            return False
        if sin != "vendedor" and v["vendedor"] and i.vendedor not in v["vendedor"]:
            return False
        if sin != "con" and v["con"]:
            if "precio" in v["con"] and not i.precio:
                return False
            if "foto" in v["con"] and not i.foto:
                return False
            if "contacto" in v["con"] and i.contacto not in ("aviso", "whatsapp"):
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

        def clave(i):
            f = i.fecha or lejos
            dia = timezone.localtime(f).date().toordinal() if timezone.is_aware(f) else f.date().toordinal()
            return (not i.destacado, i.fecha is None, -dia, -i.completo, -f.timestamp())
        return sorted(lista, key=clave)

    def _contar(self, clave, valor_de):
        base = [i for i in self.todos if self._pasa(i, sin=clave)]
        cuentas = {}
        for i in base:
            for v in valor_de(i):
                if v:
                    cuentas[v] = cuentas.get(v, 0) + 1
        return cuentas

    def url_con(self, **cambios):
        from django.http import QueryDict
        q = QueryDict(mutable=True)
        for k in list(self.get.keys()):
            if k in ("pagina", "conteo"):
                continue
            q.setlist(k, [x for x in self.get.getlist(k) if x])
        for k, v in cambios.items():
            if v:
                q.setlist(k, v if isinstance(v, list) else [v])
            elif k in q:
                del q[k]
        texto = q.urlencode()
        return f"?{texto}" if texto else "?"

    def rubros_mosaico(self):
        """Mosaicos del rubro (Telas, Hilos, Avíos, etc.)."""
        elegidos = set(self.valores["rubro"])
        base = [i for i in self.todos if self._pasa(i, sin="rubro")]
        salida = []
        for slug, r in self.rubros.items():
            n = sum(1 for i in base if i.rubro and i.rubro.slug == slug)
            activa = slug in elegidos
            if n or activa:
                salida.append({"valor": slug, "etiqueta": r.nombre, "n": n, "activa": activa,
                               "icono": r.icono if r.icono else "ph-package",
                               "url": self.url_con(rubro=None) if activa else self.url_con(rubro=slug)})
        total = {s: sum(1 for i in self.todos if i.rubro and i.rubro.slug == s) for s in (o["valor"] for o in salida)}
        return sorted(salida, key=lambda o: (-total[o["valor"]], o["etiqueta"]))

    def grupos(self):
        """Panel lateral: [{clave, titulo, multiple, opciones:[{valor, etiqueta, n, activa, nivel}]}]."""
        v = self.valores
        g = []

        def visibles(opciones):
            return [o for o in opciones if o["n"] or o["activa"]]

        con = self._contar("con", lambda i: [k for k, ok in (("precio", i.precio), ("foto", i.foto),
                                                    ("contacto", i.contacto in ("aviso", "whatsapp"))) if ok])
        g.append({"clave": "con", "titulo": "Mostrar solo", "multiple": True, "opciones": visibles([
            {"valor": s, "etiqueta": e, "n": con.get(s, 0), "activa": s in v["con"], "nivel": 0} for s, e in CON])})
        estados = self._contar("estado", lambda i: [i.estado])
        g.append({"clave": "estado", "titulo": "Estado", "multiple": True, "opciones": visibles([
            {"valor": s, "etiqueta": e, "n": estados.get(s, 0), "activa": s in v["estado"], "nivel": 0} for s, e in ESTADOS])})
        precios = self._contar("precio", lambda i: [r[0] for r in PRECIOS if i.precio is not None and i.precio >= r[2]
                                                    and (r[3] is None or i.precio <= r[3])])
        base_precio = [i for i in self.todos if self._pasa(i, sin="precio")]
        g.append({"clave": "precio", "titulo": "Precio", "multiple": False, "neutro": "Cualquier precio",
                  "nota": f"Solo {sum(1 for i in base_precio if i.precio)} de {len(base_precio)} dicen su precio; "
                          "elegir un rango esconde las demás.",
                  "opciones": visibles([{"valor": s, "etiqueta": e, "n": precios.get(s, 0), "activa": s in v["precio"],
                                         "nivel": 0} for s, e, _, _ in PRECIOS])})
        zonas = self._contar("zona", lambda i: [i.zona_slug])
        opciones = []
        elegidas = set(v["zona"])
        for a, nombre, distritos in AREAS:
            hijos = sorted(((z, n) for z, n in zonas.items() if z in distritos), key=lambda x: (-x[1], self.zonas.get(x[0], x[0])))
            n_area = sum(n for _, n in hijos)
            if not (n_area or a in elegidas):
                continue
            opciones.append({"valor": a, "etiqueta": nombre, "n": n_area, "activa": a in elegidas, "nivel": 0})
            if len(hijos) > 1 or (hijos and self.zonas.get(hijos[0][0], "") != nombre):
                opciones += [{"valor": z, "etiqueta": self.zonas.get(z, z), "n": n, "activa": z in elegidas, "nivel": 1}
                             for z, n in hijos]
        otras = sorted(((z, n) for z, n in zonas.items() if z not in _AREA_DE), key=lambda x: -x[1])
        opciones += [{"valor": z, "etiqueta": self.zonas.get(z, z), "n": n, "activa": z in elegidas, "nivel": 0} for z, n in otras]
        g.append({"clave": "zona", "titulo": "Zona", "multiple": True, "opciones": opciones})
        vend = self._contar("vendedor", lambda i: [i.vendedor])
        if sum(1 for s, _ in VENDEDORES if vend.get(s)) > 1 or v["vendedor"]:
            g.append({"clave": "vendedor", "titulo": "Quién vende", "multiple": True, "opciones": visibles([
                {"valor": s, "etiqueta": e, "n": vend.get(s, 0), "activa": s in v["vendedor"], "nivel": 0} for s, e in VENDEDORES])})
        return g

    def chips(self, grupos):
        """Filtros elegidos (para quitarlos uno por uno)."""
        salida = []
        elegidos = self.valores["rubro"]
        if elegidos:
            for slug in elegidos:
                if slug in self.rubros:
                    salida.append({"clave": "rubro", "valor": slug, "texto": self.rubros[slug].nombre})
        return salida + [{"clave": g["clave"], "valor": o["valor"], "texto": o["etiqueta"]}
                         for g in grupos for o in g["opciones"] if o["activa"]]

    def sugerencias(self):
        """Para el buscador (datalist): rubros que hay ahora, con cuántas publicaciones."""
        salida = []
        rubros_cuenta = {}
        base = [i for i in self.todos if self._pasa(i, sin="rubro")]
        for slug, r in self.rubros.items():
            n = sum(1 for i in base if i.rubro and i.rubro.slug == slug)
            if n:
                salida.append((r.nombre, n))
                rubros_cuenta[slug] = n
        return [(s, n) for s, n in salida]

    @property
    def hay_filtros(self):
        return bool(self.q or any(self.valores.values()))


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
    precio = precio_venta(texto) if texto else None
    # Percy 27-11-2026: «si comparten precio, imagen y misma máquina solo 1». Sin precio, el título solo
    # («Recta automática Juki») no prueba que sea el mismo anuncio: lo prueban la foto o el enlace.
    if texto and precio is not None:
        llaves.add(("txt", plano(producto_venta(texto) or texto), precio))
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


def rubros_de_insumos():
    from .models import Rubro
    return list(Rubro.objects.filter(nombre__in=["Telas", "Hilos", "Avíos", "Cierres", "Botones", "Etiquetas"]))


def rubro_del_texto(texto, categoria="insumo", rubros=None):
    """Deduce el rubro de un texto de publicación de tienda según los sinonimos del Rubro.
    Solo para insumos: busca palabras del texto en los sinonimos de rubros (telas, hilos, avíos, etc.).
    Percy 06-12-2026: las publicaciones de tiendas para insumos no tienen rubro asignado;
    hay que inferirlo del texto para que los mosaicos de filtros funcionen correctamente.
    `rubros` = rubros_de_insumos() ya leídos: en una carga larga evita una consulta por publicación."""
    if categoria != "insumo":
        return None
    t = plano(str(texto or ""))
    # Los rubros de insumos tienen sus sinonimos separados por coma en la base de datos
    for r in rubros_de_insumos() if rubros is None else rubros:
        if r.activo and r.sinonimos:
            # Buscar cada sinonimo como palabra completa (separado por coma o espacio)
            for sinonimo in r.sinonimos.split(","):
                sinonimo = sinonimo.strip().lower()
                if sinonimo and re.search(rf"\b{sinonimo}\b", t):
                    return r
    return None


def _item_aviso(a):
    from django.urls import reverse
    es_maquina = a.categoria == a.Categoria.MAQUINA
    tipos = [a.tipo_maquina.slug] if es_maquina and a.tipo_maquina_id else []
    vendedor = "tienda" if (a.perfil_id and a.perfil.tipo == "tienda") else "particular"
    return Item(clave=f"a{a.pk}", titulo=a.titulo, url=reverse("avisos:detalle", args=[a.pk]), tipos=tipos, marca=a.marca,
                estado=a.estado_item, precio=a.precio, zona=a.zona.nombre if a.zona_id else "",
                zona_slug=a.zona.slug if a.zona_id else "", foto=a.imagen.url if a.imagen else _media(a.foto),
                fecha=a.creado, vendedor=vendedor, vendedor_nombre=(a.perfil.nombre if a.perfil_id and a.perfil.dueno_id
                                                 else a.autor.primer_nombre if a.autor_id else ""),
                aviso=a, perfil=a.perfil, tiene_whatsapp=True, rubro=a.rubro,
                texto=plano(f"{a.titulo} {a.detalle} {a.marca} {a.que_es} {' '.join(tipos)} {a.zona.nombre if a.zona_id else ''}"),
                destacado=a.destacado, texto_completo=a.detalle)


# --- Buscador: entiende cómo escribe la gente del rubro (Claude 28-11-2026) -----------------------------------------
# Antes «overlock», «collareta», «juky» o «máquinas rectas» daban 0 porque se buscaba la palabra tal cual en el anuncio.
# Ahora la búsqueda se lee como una máquina (tipo, marca, estado) y solo lo que sobra se busca en el texto.

SINONIMOS = {
    "overlock": "remalladora", "overlok": "remalladora", "owerlock": "remalladora", "remalle": "remalladora",
    "remalles": "remalladora", "remalla": "remalladora", "remallo": "remalladora", "fileteadora": "remalladora",
    "remalladoras": "remalladora", "collareta": "collaretera", "collaretas": "collaretera", "colleretera": "collaretera",
    "recubridor": "recubridora", "rectas": "recta", "planas": "recta", "plana": "recta", "ojal": "ojaladora",
    "atraque": "atracadora", "bordado": "bordadora", "bordadoras": "bordadora", "segunda": "usada", "usado": "usada",
    "repuestos": "repuesto", "pretina": "pretinadora", "tapete": "tapetera", "elastiquera": "multiagujas",
    "cortadoras": "cortadora", "planchas": "plancha", "usadas": "usada", "nuevas": "nueva", "semi": "seminueva",
}
# palabras que no dicen qué máquina buscas
_STOP = {"maquina", "maquinas", "de", "del", "para", "en", "la", "el", "las", "los", "un", "una", "y", "o", "con",
         "venta", "vendo", "busco", "compro", "industrial", "industriales", "coser", "costura", "textil", "que", "se",
         "vende", "precio", "oferta", "ocasion", "lima", "a", "x", "por", "mi", "mano"}
# «barata», «económica»: no filtran, ordenan por menor precio (council UX)
_BARATA = {"barata", "baratas", "barato", "baratos", "economica", "economicas", "economico", "economicos"}
# palabras que ya entendió el tipo de máquina («remalladora 5 hilos», «recta corta hilo»)
_DEL_TIPO = {"hilo", "hilos", "mecanica", "electronica", "automatica", "corta", "ahorradora", "puntada", "seguridad",
             "cinco", "cuatro", "tres", "codo", "pata", "gallo", "circular", "vertical", "disco", "casera", "familiar",
             "domestica", "pedal", "servo", "computarizada", "mellicera", "camisera", "aguja", "agujas", "cover",
             "3", "4", "5", "1"}
_ZONA_ALIAS = {"sjl": "san juan de lurigancho", "smp": "san martin de porres", "sjm": "san juan de miraflores",
               "vmt": "villa maria del triunfo", "ves": "villa el salvador", "olivos": "los olivos"}
_MARCAS_PLANO = {m.lower(): m for m in MARCAS}


class Consulta:
    """Lo que escribió la persona, leído como una máquina: tipos, marca, estado y las palabras que sobran."""

    def __init__(self, q):
        self.q = plano(q)[:80]
        palabras = []
        for w in re.findall(r"[a-z0-9]+", self.q):
            w = SINONIMOS.get(w, w)
            if len(w) >= 4 and w not in _STOP and w not in _DEL_TIPO and not _solo_tipo(w):
                parecida = difflib.get_close_matches(w, list(_MARCAS_PLANO), n=1, cutoff=0.74)
                if parecida:  # «juky» → juki, «siruva» → siruba
                    w = parecida[0]
            palabras.append(w)
        texto = " ".join(palabras)
        c = clasificar(texto)
        self.tipos, self.marca = c["tipos"], c["marca"]
        self.estado = c["estado"] if re.search(r"\b(usad|nuev|seminuev|reacond)", texto) else ""
        self.barata = any(w in _BARATA for w in palabras)
        self.resto = []
        for w in palabras:
            if w in _BARATA:
                continue
            if w in _STOP or (self.tipos and w in _DEL_TIPO) or len(w) < 2:
                continue
            solo = clasificar(w)
            if solo["tipos"] or solo["marca"] or w in {"usada", "usado", "nueva", "nuevo", "seminueva", "reacondicionada"}:
                continue
            if len(w) > 5 and w[-4:] in ("itas", "itos"):  # «pesaditas» → «pesadas»
                w = w[:-4] + w[-2:]
            elif len(w) > 5 and w[-3:] in ("ita", "ito"):  # «pesadita» → «pesada»
                w = w[:-3] + w[-1]
            self.resto.append(_ZONA_ALIAS.get(w, w))
        self.vacia = not (self.tipos or self.marca or self.estado or self.resto)

    def pasa(self, i, tipos_de, con_resto=True):
        if self.tipos and not (set(i.tipos) & tipos_de(self.tipos)):
            return False
        if self.marca and i.marca != self.marca and self.marca.lower() not in i.texto:
            return False
        if self.estado and i.estado != self.estado:
            return False
        if con_resto:
            for w in self.resto:  # «pesada», «jeans», «gamarra»: en el texto (singular o plural)
                raiz = w[:-1] if len(w) > 4 and w.endswith("s") else w
                if raiz not in i.texto:
                    return False
        return True


def _solo_tipo(w):
    return bool(clasificar(w)["tipos"])


# --- Filtros ------------------------------------------------------------------------------------------------------

PRECIOS = [("hasta-500", "Hasta S/ 500", 0, 500), ("500-1500", "S/ 500 a 1,500", 500, 1500),
           ("1500-3000", "S/ 1,500 a 3,000", 1500, 3000), ("mas-3000", "Más de S/ 3,000", 3000, None)]
ESTADOS = [("nueva", "Nueva"), ("usada", "Usada"), ("reacondicionada", "Reacondicionada")]
VENDEDORES = [("tienda", "Tienda o vendedor"), ("particular", "Persona (vende la suya)")]
ORDENES = [("recientes", "Más recientes"), ("precio-asc", "Menor precio"), ("precio-desc", "Mayor precio")]
# Claude 28-11-2026: «Mostrar solo» lo que sirve para decidir rápido
CON = [("precio", "Con precio"), ("foto", "Con foto"), ("contacto", "Con WhatsApp o mensaje")]
# zonas agrupadas como se habla en Lima; elegir el grupo marca todos sus distritos
AREAS = [
    ("area-centro", "Gamarra y Lima Centro", {"gamarra", "gamarra-qa", "la-victoria", "cercado-de-lima", "brena", "rimac",
                                              "san-luis", "surquillo"}),
    ("area-norte", "Lima Norte", {"san-martin-de-porres", "los-olivos", "comas", "puente-piedra", "carabayllo",
                                  "independencia"}),
    ("area-este", "Lima Este", {"san-juan-de-lurigancho", "ate", "santa-anita", "el-agustino", "chaclacayo",
                                "lurigancho-chosica"}),
    ("area-sur", "Lima Sur", {"villa-el-salvador", "villa-maria-del-triunfo", "san-juan-de-miraflores", "chorrillos"}),
    ("area-callao", "Callao", {"callao"}),
]
_AREA_DE = {z: a for a, _, zs in AREAS for z in zs}
# íconos de los mosaicos de tipo (los que trae el juego de íconos del sitio)
ICONOS_TIPO = {"cortadora-vertical": "ph-scissors", "cortadora-circular": "ph-scissors", "bordadora": "ph-sparkle",
               "repuestos-y-motores": "ph-wrench", "plancha-industrial": "ph-drop", "estampadora": "ph-paint-brush",
               "multiagujas": "ph-stack", "familiar": "ph-house"}


class FiltroMaquinas:
    """Filtros de /maquinas/ con conteos que respetan los demás filtros elegidos (como en Talleres).
    Claude 28-11-2026: el tipo se elige con mosaicos de un toque (uno a la vez) y el subtipo aparece después;
    «Mostrar solo» con precio / foto / contacto; zonas agrupadas; opciones en 0 ocultas."""
    CLAVES = ("tipo", "marca", "estado", "zona", "precio", "vendedor", "con")

    def __init__(self, get, items):
        from .models import TipoMaquina, Zona
        self.get = get
        self.consulta = Consulta(get.get("q", ""))
        self.q = self.consulta.q
        self.orden = get.get("orden") if get.get("orden") in dict(ORDENES) else "recientes"
        self.orden_por_barata = self.consulta.barata and not get.get("orden")
        if self.orden_por_barata:
            self.orden = "precio-asc"
        self.valores = {c: [v for v in get.getlist(c) if v] for c in self.CLAVES}
        tipos = list(TipoMaquina.objects.filter(activo=True).select_related("padre"))
        self.tipos = {t.slug: t for t in tipos}
        self.hijos = {}
        for t in tipos:
            if t.padre_id:
                self.hijos.setdefault(t.padre.slug, set()).add(t.slug)
        self.zonas = dict(Zona.objects.filter(activo=True).values_list("slug", "nombre"))
        self.todos = items
        self.con_resto = True
        self.aviso_q = ""
        resultados = [i for i in items if self._pasa(i)]
        if not resultados and self.consulta.resto and not self.consulta.vacia:
            # «recta pesadita»: no encontramos «pesadita», pero sí rectas → se muestran y se avisa
            self.con_resto = False
            resultados = [i for i in items if self._pasa(i)]
            if resultados:
                self.aviso_q = " ".join(self.consulta.resto)
        self.resultados = self._ordenar(resultados)

    # un tipo padre («recta») incluye a sus hijos («recta-automatica»…) y los anuncios que solo dicen «recta»
    def _tipos_de(self, slugs):
        salida = set()
        for s in slugs:
            salida.add(s)
            salida |= self.hijos.get(s, set())
        return salida

    def _zonas_de(self, valores):
        salida = set()
        for v in valores:
            area = next((zs for a, _, zs in AREAS if a == v), None)
            salida |= area if area is not None else {v}
        return salida

    def _pasa(self, i, sin=None):
        v = self.valores
        if not self.consulta.vacia and not self.consulta.pasa(i, self._tipos_de, self.con_resto):
            return False
        if sin != "tipo" and v["tipo"] and not (set(i.tipos) & self._tipos_de(v["tipo"])):
            return False
        if sin != "marca" and v["marca"] and i.marca.lower() not in {m.lower() for m in v["marca"]}:
            return False
        if sin != "estado" and v["estado"] and i.estado not in v["estado"]:
            return False
        if sin != "zona" and v["zona"] and i.zona_slug not in self._zonas_de(v["zona"]):
            return False
        if sin != "vendedor" and v["vendedor"] and i.vendedor not in v["vendedor"]:
            return False
        if sin != "con" and v["con"]:
            if "precio" in v["con"] and not i.precio:
                return False
            if "foto" in v["con"] and not i.foto:
                return False
            if "contacto" in v["con"] and i.contacto not in ("aviso", "whatsapp"):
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

        def clave(i):
            f = i.fecha or lejos
            dia = timezone.localtime(f).date().toordinal() if timezone.is_aware(f) else f.date().toordinal()
            # destacados primero; luego lo del día más nuevo y, dentro del mismo día, lo que dice más (foto, precio…)
            return (not i.destacado, i.fecha is None, -dia, -i.completo, -f.timestamp())
        return sorted(lista, key=clave)

    def _contar(self, clave, valor_de):
        base = [i for i in self.todos if self._pasa(i, sin=clave)]
        cuentas = {}
        for i in base:
            for v in valor_de(i):
                if v:
                    cuentas[v] = cuentas.get(v, 0) + 1
        return cuentas

    # --- enlaces que cambian un filtro (mosaicos y subtipos: uno a la vez, se reemplaza) ---
    def url_con(self, **cambios):
        from django.http import QueryDict
        q = QueryDict(mutable=True)
        for k in list(self.get.keys()):
            if k in ("pagina", "conteo"):
                continue
            q.setlist(k, [x for x in self.get.getlist(k) if x])
        for k, v in cambios.items():
            if v:
                q.setlist(k, v if isinstance(v, list) else [v])
            elif k in q:
                del q[k]
        texto = q.urlencode()
        return f"?{texto}" if texto else "?"

    def tipos_mosaico(self):
        """Mosaicos «¿Qué máquina buscas?»: tipos principales con máquinas (cuentan a sus hijos), del que más tiene."""
        elegidos = set(self.valores["tipo"])
        raiz_elegida = {self.tipos[s].padre.slug if s in self.tipos and self.tipos[s].padre_id else s for s in elegidos}
        base = [i for i in self.todos if self._pasa(i, sin="tipo")]
        salida = []
        for t in self.tipos.values():
            if t.padre_id:
                continue
            familia = self._tipos_de([t.slug])
            n = sum(1 for i in base if set(i.tipos) & familia)
            activa = t.slug in raiz_elegida
            if n or activa:
                salida.append({"valor": t.slug, "etiqueta": t.nombre.split(" (")[0], "n": n, "activa": activa,
                               "icono": ICONOS_TIPO.get(t.slug, "ph-needle"),
                               "url": self.url_con(tipo=None) if activa else self.url_con(tipo=t.slug)})
        total = {s: sum(1 for i in self.todos if set(i.tipos) & self._tipos_de([s])) for s in (o["valor"] for o in salida)}
        return sorted(salida, key=lambda o: (-total[o["valor"]], o["etiqueta"]))

    def subtipos(self):
        """Si eligió un tipo con variantes (Recta, Remalladora): «Todas · Mecánica · Electrónica · Automática»."""
        elegidos = self.valores["tipo"]
        if not elegidos or elegidos[0] not in self.tipos:
            return None
        t = self.tipos[elegidos[0]]
        padre = t.padre if t.padre_id else t
        hijos = sorted((self.tipos[h] for h in self.hijos.get(padre.slug, ())), key=lambda h: (h.orden, h.nombre))
        if not hijos:
            return None
        base = [i for i in self.todos if self._pasa(i, sin="tipo")]
        n_padre = sum(1 for i in base if set(i.tipos) & self._tipos_de([padre.slug]))
        opciones = [{"etiqueta": "Todas", "n": n_padre, "activa": elegidos[0] == padre.slug, "url": self.url_con(tipo=padre.slug)}]
        for h in hijos:
            n = sum(1 for i in base if h.slug in i.tipos)
            corto = h.nombre.replace(padre.nombre, "").strip() or h.nombre
            if n or h.slug in elegidos:
                opciones.append({"etiqueta": corto[:1].upper() + corto[1:], "n": n, "activa": h.slug in elegidos,
                                 "url": self.url_con(tipo=h.slug)})
        sin_detalle = n_padre - sum(o["n"] for o in opciones[1:])
        falta = {"recta": "si son mecánicas, electrónicas o automáticas",
                 "remalladora": "cuántos hilos tienen"}.get(padre.slug, f"qué {padre.nombre.lower()} es")
        return {"padre": padre.nombre, "opciones": opciones, "sin_detalle": max(sin_detalle, 0), "falta": falta}

    def grupos(self):
        """Panel lateral: [{clave, titulo, multiple, opciones:[{valor, etiqueta, n, activa, nivel}]}]. El tipo va en
        los mosaicos de arriba. Las opciones en 0 no se muestran (salvo que estén elegidas)."""
        v = self.valores
        g = []

        def visibles(opciones):
            return [o for o in opciones if o["n"] or o["activa"]]

        con = self._contar("con", lambda i: [k for k, ok in (("precio", i.precio), ("foto", i.foto),
                                                            ("contacto", i.contacto in ("aviso", "whatsapp"))) if ok])
        g.append({"clave": "con", "titulo": "Mostrar solo", "multiple": True, "opciones": visibles([
            {"valor": s, "etiqueta": e, "n": con.get(s, 0), "activa": s in v["con"], "nivel": 0} for s, e in CON])})
        marcas = self._contar("marca", lambda i: [i.marca])
        g.append({"clave": "marca", "titulo": "Marca", "multiple": True, "opciones": visibles([
            {"valor": m, "etiqueta": m, "n": n, "activa": m.lower() in {x.lower() for x in v["marca"]}, "nivel": 0}
            for m, n in sorted(marcas.items(), key=lambda x: (-x[1], x[0]))] +
            [{"valor": m, "etiqueta": m, "n": 0, "activa": True, "nivel": 0} for m in v["marca"] if m not in marcas])})
        estados = self._contar("estado", lambda i: [i.estado])
        g.append({"clave": "estado", "titulo": "Estado", "multiple": True, "opciones": visibles([
            {"valor": s, "etiqueta": e, "n": estados.get(s, 0), "activa": s in v["estado"], "nivel": 0} for s, e in ESTADOS])})
        precios = self._contar("precio", lambda i: [r[0] for r in PRECIOS if i.precio is not None and i.precio >= r[2]
                                                    and (r[3] is None or i.precio <= r[3])])
        base_precio = [i for i in self.todos if self._pasa(i, sin="precio")]
        g.append({"clave": "precio", "titulo": "Precio", "multiple": False, "neutro": "Cualquier precio",
                  "nota": f"Solo {sum(1 for i in base_precio if i.precio)} de {len(base_precio)} dicen su precio; "
                          "elegir un rango esconde las demás.",
                  "opciones": visibles([{"valor": s, "etiqueta": e, "n": precios.get(s, 0), "activa": s in v["precio"],
                                         "nivel": 0} for s, e, _, _ in PRECIOS])})
        zonas = self._contar("zona", lambda i: [i.zona_slug])
        opciones = []
        elegidas = set(v["zona"])
        for a, nombre, distritos in AREAS:
            hijos = sorted(((z, n) for z, n in zonas.items() if z in distritos), key=lambda x: (-x[1], self.zonas.get(x[0], x[0])))
            n_area = sum(n for _, n in hijos)
            if not (n_area or a in elegidas):
                continue
            opciones.append({"valor": a, "etiqueta": nombre, "n": n_area, "activa": a in elegidas, "nivel": 0})
            if len(hijos) > 1 or (hijos and self.zonas.get(hijos[0][0], "") != nombre):
                opciones += [{"valor": z, "etiqueta": self.zonas.get(z, z), "n": n, "activa": z in elegidas, "nivel": 1}
                             for z, n in hijos]
        otras = sorted(((z, n) for z, n in zonas.items() if z not in _AREA_DE), key=lambda x: -x[1])
        opciones += [{"valor": z, "etiqueta": self.zonas.get(z, z), "n": n, "activa": z in elegidas, "nivel": 0} for z, n in otras]
        g.append({"clave": "zona", "titulo": "Zona", "multiple": True, "opciones": opciones})
        vend = self._contar("vendedor", lambda i: [i.vendedor])
        if sum(1 for s, _ in VENDEDORES if vend.get(s)) > 1 or v["vendedor"]:  # con un solo tipo de vendedor no sirve
            g.append({"clave": "vendedor", "titulo": "Quién vende", "multiple": True, "opciones": visibles([
                {"valor": s, "etiqueta": e, "n": vend.get(s, 0), "activa": s in v["vendedor"], "nivel": 0} for s, e in VENDEDORES])})
        return g

    def chips(self, grupos):
        """Filtros elegidos (para quitarlos uno por uno). Incluye el tipo, que no está en el panel."""
        salida = [{"clave": "tipo", "valor": s, "texto": self.tipos[s].nombre if s in self.tipos else s}
                  for s in self.valores["tipo"]]
        return salida + [{"clave": g["clave"], "valor": o["valor"], "texto": o["etiqueta"]}
                         for g in grupos for o in g["opciones"] if o["activa"]]

    def sugerencias(self):
        """Para el buscador (datalist): tipos y marcas que hay ahora, con cuántas máquinas."""
        salida, vistos = [], set()
        for t in self.tipos.values():
            n = sum(1 for i in self.todos if set(i.tipos) & self._tipos_de([t.slug]))
            if n:
                salida.append((t.nombre.split(" (")[0], n))
        marcas = {}
        for i in self.todos:
            if i.marca:
                marcas[i.marca] = marcas.get(i.marca, 0) + 1
        salida += sorted(marcas.items(), key=lambda x: -x[1])
        return [(s, n) for s, n in salida if not (s in vistos or vistos.add(s))]

    @property
    def hay_filtros(self):
        return bool(self.q or any(self.valores.values()))
