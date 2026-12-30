"""Leads de fichas importadas → Avisos (Percy 07-12-2026).

«En el directorio solo los que se han registrado en ChambaTex; en máquinas, las de los talleres; las ventas van en
avisos; que no omitas ningún lead en la zona de avisos». Las fichas importadas del buscador de Hipertex ya no salen en
el Directorio: cada publicación suya (ya limpia por `importar_hipertex`: celulares tapados, foto recortada) se vuelve
un aviso importado del tipo que le toca:

- tienda      → «Vendo» (máquina o insumo) o «Busco comprar», con tipo de máquina, marca, estado, precio y rubro.
- proveedor   → «Ofrezco un servicio».
- taller      → «Ofrezco un servicio» (los «se necesita costurero…» ya son «Busco personal»: importar_avisos_personal).
- maquinista  → «Ofrezco mi trabajo».

Corre DESPUÉS de `importar_hipertex` y `importar_avisos_personal`. No toca fichas reclamadas (las maneja su dueño) ni
avisos ocultados por moderación. Como los demás importados, salen 7 días desde su publicación (Aviso.vigentes()).
"""
import hashlib
import re
from pathlib import Path
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from avisos.management.commands.importar_avisos_personal import RE_REVISAR, limpiar_extra, momento, sin_cambios, titulo_aviso
from avisos.models import REF_SIN_FICHA, Aviso
from avisos.repetidos import Indice
from directorio import maquinas as M
from directorio.models import Perfil, Tipo, TipoMaquina
# El buzón del monitor lo publica solo sitio/buzon_consumidor.py. Hasta el 23-12-2026 este comando también lo leía:
# creaba copias sin ficha (invisibles) y le quitaba la ficha a los avisos buenos.

# Claude 07-12-2026 (council QA, Ley 29733): fotos donde se lee un celular que el OCR no tapó. Una ruta por línea
# (p. ej. anuncios/d15a13e81129037f.webp). Vive solo en la PC (datos/ no se sube); la sincronización corre desde aquí,
# así que también protege a la web: esos avisos se crean y se mantienen OCULTOS.
FOTOS_BLOQUEADAS = Path(__file__).resolve().parents[3] / "datos" / "fotos_con_celular.txt"


def fotos_bloqueadas():
    try:
        return {l.strip() for l in FOTOS_BLOQUEADAS.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    except OSError:
        return set()

DIAS_VIGENCIA = 30  # Percy 09-12-2026: máquinas y personal se ven 30 días (los demás siguen en 7 por Aviso.vigentes)
# una publicación de taller que pide gente es «Busco personal» (la crea importar_avisos_personal), no un servicio
RE_PIDE_PERSONAL = re.compile(r"\b(se\s+necesita|necesito|se\s+busca|busco|buscamos|requiero|solicito|se\s+requiere)\b"
                              r"[^.\n]{0,40}\b(costurer|rect(er|ist)|remall|recub|operari|ayudante|maquinist|personal|"
                              r"cortador|planchador|habilitador|basteador|bordador|estampador|empaquetador)", re.I)
# Percy 07-12-2026 («antes había más leads de habilitadores»): «busco trabajo de ayudante» es alguien que OFRECE su
# trabajo; RE_PIDE_PERSONAL lo tomaba por un taller que pide gente y lo descartaba (34 de 40 habilitadores sin aviso).
RE_OFRECE_TRABAJO = re.compile(r"\b(busc\w*|necesit\w*|requier\w*)\s+(un\s+|una\s+)?(trabajo|chamba|empleo|chambita)\b"
                               r"|\bme\s+ofrezco\b|\bofrezco\s+mis\s+servicios\b|\bestoy\s+disponible\b", re.I)


def pide_personal(texto):
    return bool(RE_PIDE_PERSONAL.search(texto)) and not RE_OFRECE_TRABAJO.search(texto)


# Percy 21-12-2026 («corrige para que no pase, no vayas a filtrar las máquinas que sí son de coser»): M.clasificar toma
# «recta», «plana» o «cortadora» sueltas como máquina, y así entraron a «Vendo» una falda recta, sandalias planas,
# «cortadoras de cabello» y un cortador que ofrece su trabajo. Se descarta solo si nombra ese otro producto ANTES que
# una máquina; ante cualquier palabra de costura, marca o «vendo recta» el aviso se queda.
RE_SI_ES_MAQUINA = re.compile(
    r"\bmaquinas?\b|\bcoser\b|\bcostura\b|remall|overl?o[ck]|mel+[iy][sc]|recubr|collaret|tapeter|ojal|botoner|atracad|bordador|"
    r"pretin|multiaguja|elastiquer|cerradora|repuesto|prensatela|\bmotor|cabezal|\baguja|\b(vendo|vende|venden|venta|remato|"
    r"remate|ocasion|oferta)\b.{0,25}\b(rectas?|planas?|cortadoras?)\b|\brectas? (industrial|automatic|semi|mecanic|"
    r"electronic|pesada|liviana)|\bcortadoras? (de )?(telas?|textil|circular|vertical|\d+)")
RE_OTRO_PRODUCTO = re.compile(
    r"\bbarras? (rectas?|planas?|olimpic\w*)|\bmancuernas?\b|\bcamillas?\b|\bbolsas? de polietileno|\bsandalias?\b|"
    r"\bzapatillas?\b|\boverol(es)?\b|\b(mini ?)?faldas?\b|\bcartucheras?\b|\bsombreros?\b|"
    r"\bcortador(a|as|es)? de (cabello|pelo|cesped|pasto|fiambres?|papel)\b")
RE_PERSONA = re.compile(r"^\W*(hola\W+|buen[oa]s \w+\W+)*soy (una? )?(cortador|costurer|maquinist|remallador|rectist|rectero|"
                        r"encimador|tizador|habilitador)")
RE_NOMBRA_MAQUINA = re.compile(r"\b(rectas?|planas?|cortadoras?)\b(?! de (cabello|pelo|cesped|pasto|fiambre|papel))")


def no_es_maquina(texto):
    """True si el anuncio es otro producto (o una persona) que solo comparte una palabra con las máquinas de coser."""
    t = M.plano(texto)
    if RE_PERSONA.search(t):
        return not re.search(r"\b(vendo|se vende|remato)\b", t)
    if RE_SI_ES_MAQUINA.search(t):
        return False
    otro = RE_OTRO_PRODUCTO.search(t[:120])
    if not otro:
        return False
    maquina = RE_NOMBRA_MAQUINA.search(t)
    return maquina is None or otro.start() < maquina.start()


def _ref_lead(crudo, url="", img=""):
    """Identidad estable de una publicación, usada por TODAS las rutas (fichas, buzón JSONL, manual).

    El texto es la identidad: el mismo mensaje llega con y sin enlace/foto y debe colidir en un solo
    ref. Si no hay texto, se usa el enlace/foto. Prefijo "0|" compartido para que las rutas se
    deduplican entre sí (antes cada ruta hacía sha1 con sal/distintos prefijos y el enlace como
    clave cuando existía, así el mismo lead se creaba 2-3 veces).
    """
    clave = (crudo or url or img)[:120]
    return "hxl:" + hashlib.sha1(f"0|{clave}".encode()).hexdigest()[:40]


TIPO_POR_FICHA = {Tipo.PROVEEDOR: Aviso.Tipo.SERVICIO, Tipo.TALLER: Aviso.Tipo.SERVICIO, Tipo.MAQUINISTA: Aviso.Tipo.TRABAJO}


def _titulo_libre(perfil, texto, respaldo):
    """La primera línea del anuncio, con la zona; si no hay texto, `respaldo`."""
    t = titulo_aviso(perfil, texto or "")
    return t if texto else respaldo


class Command(BaseCommand):
    help = "Pasa a Avisos las publicaciones de las fichas importadas (ventas, servicios, ofrezco mi trabajo)"

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=7, help="Solo publicaciones de los últimos N días (0 = todas)")

    def handle(self, *args, **o):
        desde = timezone.now() - timedelta(days=o["dias"]) if o["dias"] else None
        nombres = dict(TipoMaquina.objects.values_list("slug", "nombre"))
        bloqueadas = fotos_bloqueadas()
        tipos_maq = {t.slug: t for t in TipoMaquina.objects.all()}
        n = {"creados": 0, "actualizados": 0, "sin_cambios": 0, "repetidos": 0, "personal": 0,
             "revision": 0, "sin_fecha": 0, "otra_cosa": 0}
        por_tipo = {}
        personal = set(Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO)
                       .exclude(enlace="").values_list("enlace", flat=True))
        fotos_personal = set(Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO)
                             .exclude(foto="").values_list("foto", flat=True))
        vistos = set()
        # foto que puso el buzón: la ficha que llega sin ella no la borra
        from sitio.models import RecepcionBuzon
        con_foto = set(RecepcionBuzon.objects.filter(tipo_objeto="aviso", detalle="con_foto").values_list("objeto_id", flat=True))
        # Percy 25-12-2026: el índice también trae los «Busca personal» (tipo PERSONAL), porque los dos
        # comandos leen los mismos anuncios con prefijos distintos (hx: y hxl:) y sin esto el mismo
        # post se creaba dos veces, uno por cada ruta.
        indice = Indice(Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO).order_by("pk"))
        fichas_activas = set(Perfil.objects.filter(activo=True).values_list("pk", flat=True))
        tocados = set()  # la misma publicación en varios grupos: vale la más nueva
        rubros_insumo = M.rubros_de_insumos()
        qs = (Perfil.objects.filter(activo=True, dueno__isnull=True, origen=Perfil.Origen.IMPORTADO)
              .exclude(enlaces=[]).select_related("zona").prefetch_related("rubros"))
        if desde:
            qs = qs.filter(ultimo_anuncio__gte=desde.date())
        for p in list(qs):  # se lee todo antes de escribir (SQLite se bloquea con un cursor abierto)
            listos = []
            rubros = [r.slug for r in p.rubros.all()]
            vende_maquinas = not rubros or any("maquina" in r or "repuesto" in r for r in rubros)
            for e in sorted(p.enlaces or [], key=lambda e: str(e.get("iso") or e.get("fecha") or ""), reverse=True):
                crudo = str(e.get("texto") or "")
                img = str(e.get("img") or "")
                if not (crudo or img):
                    continue
                cuando = momento(e.get("iso") or e.get("fecha"))
                if cuando is None:
                    n["sin_fecha"] += 1
                    continue
                if desde and cuando < desde:
                    continue
                url = str(e.get("url") or "").split("?")[0]
                if url in personal or (img and img in fotos_personal):
                    n["personal"] += 1  # ya es un aviso «Busco personal»
                    continue
                if M.es_repetido(e, vistos):
                    n["repetidos"] += 1
                    continue
                texto = limpiar_extra(crudo)
                datos = {"categoria": "", "tipo_maquina": None, "marca": "", "estado_item": "", "precio": None, "rubro": None}
                if p.tipo == Tipo.TIENDA:
                    c = M.clasificar(crudo)
                    if c["extranjero"] or M._RE_NO_VENTA.search(M.plano(crudo)):
                        continue
                    if c["tipos"] and no_es_maquina(crudo):
                        n["otra_cosa"] += 1
                        continue
                    es_maquina = c["maquina"] or (vende_maquinas and not c["insumo"])
                    tipo = Aviso.Tipo.COMPRA if c["compra"] else Aviso.Tipo.VENTA
                    datos["categoria"] = "maquina" if es_maquina else "insumo"
                    if es_maquina:
                        principales = M.tipos_principales(c["tipos"])
                        datos["tipo_maquina"] = tipos_maq.get(principales[0]) if principales else None
                        datos["marca"] = (c["marca"] or "")[:40]
                        datos["estado_item"] = c["estado"] if c["estado"] in dict(Aviso.EstadoItem.choices) else ""
                        titulo = M.titulo_item(crudo, c, nombres) or ("Busco máquina" if c["compra"] else "Máquina en venta")
                    else:
                        datos["rubro"] = M.rubro_del_texto(crudo, "insumo", rubros_insumo)
                        titulo = _titulo_libre(p, texto, "Telas e insumos en venta")
                    if tipo == Aviso.Tipo.VENTA:
                        from sitio.templatetags.chambatex import precio_venta
                        precio = precio_venta(crudo)
                        if precio is not None and es_maquina and precio < M.PRECIO_MIN_MAQUINA:
                            precio = None
                        datos["precio"] = precio
                else:
                    if pide_personal(crudo):
                        n["personal"] += 1
                        continue
                    tipo = TIPO_POR_FICHA.get(p.tipo)
                    if tipo is None:
                        continue
                    respaldo = "Ofrezco mi trabajo" if tipo == Aviso.Tipo.TRABAJO else "Ofrezco servicio textil"
                    titulo = _titulo_libre(p, texto, respaldo)
                ref = _ref_lead(crudo, url, img)
                base = {"autor": None, "tipo": tipo, "origen": Aviso.Origen.IMPORTADO, "perfil": p,
                        "titulo": titulo[:90], "detalle": (texto or "Mira la foto del anuncio.")[:1200], "zona": p.zona,
                        "creado": cuando, "vence": cuando + timedelta(days=DIAS_VIGENCIA),
                        "enlace": url, "foto": img[:200], **datos}
                aviso = indice.buscar(ref=ref, enlace=url, texto=base["detalle"], perfil_id=p.pk, tipo=tipo)
                if aviso is None:
                    aviso = Aviso(origen_ref=ref, **base)  # se guarda abajo; anotado ya para no repetirlo en esta vuelta
                    indice.anotar(aviso)
                else:
                    if id(aviso) in tocados:
                        n["repetidos"] += 1
                        continue
                    tapar = img in bloqueadas and aviso.estado != Aviso.Estado.OCULTO
                    # ya salió con otra ficha que se ve, o sin ficha a propósito (compra de máquinas y ropa por mayor)
                    ajeno = (aviso.perfil_id != p.pk and aviso.perfil_id in fichas_activas
                             or aviso.origen_ref.startswith(REF_SIN_FICHA))
                    if ajeno and not tapar:
                        n["repetidos"] += 1
                        continue
                    if not img and aviso.pk in con_foto and aviso.foto not in bloqueadas:
                        base["foto"] = aviso.foto
                    if not tapar and sin_cambios(aviso, base):
                        tocados.add(id(aviso))
                        n["sin_cambios"] += 1
                        continue
                    if ajeno:
                        base = {}  # solo se oculta
                tocados.add(id(aviso))
                listos.append((aviso, crudo, img, base))
            if not listos:
                continue
            with transaction.atomic():
                for aviso, crudo, img, base in listos:
                    if aviso.pk is None:
                        revisar = bool(RE_REVISAR.search(crudo)) or img in bloqueadas
                        n["revision"] += revisar
                        aviso.estado = Aviso.Estado.OCULTO if revisar else Aviso.Estado.ACTIVO
                        aviso.save()
                        n["creados"] += 1
                        por_tipo[aviso.tipo] = por_tipo.get(aviso.tipo, 0) + 1
                        continue
                    if not Aviso.objects.filter(pk=aviso.pk).exists():
                        continue  # lo borraron mientras corría la carga
                    if img in bloqueadas:
                        base["estado"] = Aviso.Estado.OCULTO
                    for k, v in base.items():  # no cambia su estado: si moderación lo ocultó, sigue oculto
                        setattr(aviso, k, v)
                    # solo estos campos: el aviso se leyó al empezar y el equipo pudo ocultarlo mientras tanto
                    aviso.save(update_fields=list(base))
                    n["actualizados"] += 1
        etiquetas = dict(Aviso.Tipo.choices)
        detalle = ", ".join(f"{etiquetas[t]} {c}" for t, c in sorted(por_tipo.items(), key=lambda x: -x[1])) or "ninguno"
        self.stdout.write(self.style.SUCCESS(
            f"Leads a Avisos: creados {n['creados']} ({detalle}; {n['revision']} para revisar en el admin), actualizados "
            f"{n['actualizados']}, sin cambios {n['sin_cambios']}, repetidos {n['repetidos']}, ya eran «Busco personal» "
            f"{n['personal']}, sin fecha {n['sin_fecha']}, no eran máquinas {n['otra_cosa']}"))
