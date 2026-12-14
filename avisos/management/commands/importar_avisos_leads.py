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

from avisos.management.commands.importar_avisos_personal import (RE_REVISAR, avisos_guardados, limpiar_extra, momento,
                                                                 sin_cambios, titulo_aviso)
from avisos.models import Aviso
from directorio import maquinas as M
from directorio.models import Perfil, Tipo, TipoMaquina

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
             "revision": 0, "sin_fecha": 0}
        por_tipo = {}
        personal = set(Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO)
                       .exclude(enlace="").values_list("enlace", flat=True))
        fotos_personal = set(Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO)
                             .exclude(foto="").values_list("foto", flat=True))
        vistos = set()
        guardados = avisos_guardados("hxl:")
        rubros_insumo = M.rubros_de_insumos()
        qs = (Perfil.objects.filter(activo=True, dueno__isnull=True, origen=Perfil.Origen.IMPORTADO)
              .exclude(enlaces=[]).select_related("zona").prefetch_related("rubros", "busca_personal"))
        if desde:
            qs = qs.filter(ultimo_anuncio__gte=desde.date())
        for p in list(qs):  # se lee todo antes de escribir (SQLite se bloquea con un cursor abierto)
            listos = []
            rubros = [r.slug for r in p.rubros.all()]
            vende_maquinas = not rubros or any("maquina" in r or "repuesto" in r for r in rubros)
            for e in p.enlaces or []:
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
                clave = url or img or crudo[:120]
                ref = "hxl:" + hashlib.sha1(f"{p.pk}|{clave}".encode()).hexdigest()[:40]
                base = {"autor": None, "tipo": tipo, "origen": Aviso.Origen.IMPORTADO, "perfil": p,
                        "titulo": titulo[:90], "detalle": (texto or "Mira la foto del anuncio.")[:1200], "zona": p.zona,
                        "creado": cuando, "vence": cuando + timedelta(days=DIAS_VIGENCIA),
                        "enlace": url, "foto": img[:200], **datos}
                g = guardados.get(ref)
                if g and sin_cambios(g, base) and (img not in bloqueadas or g.estado == Aviso.Estado.OCULTO):
                    n["sin_cambios"] += 1
                    continue
                listos.append((tipo, crudo, img, cuando, ref, base))
            if not listos:
                continue
            with transaction.atomic():
                for tipo, crudo, img, cuando, ref, base in listos:
                    aviso = Aviso.objects.filter(origen_ref=ref).first()
                    if aviso is None:
                        # council QA 07-12-2026: la clave cambia si la publicación gana foto después (o cambia el
                        # limpiador). La misma publicación = mismo perfil, misma hora y mismo tipo: se actualiza, no se duplica.
                        aviso = Aviso.objects.filter(origen_ref__startswith="hxl:", perfil=p, creado=cuando, tipo=tipo).first()
                        if aviso is not None:
                            aviso.origen_ref = ref
                            aviso.save(update_fields=["origen_ref"])
                    if aviso is None:
                        revisar = bool(RE_REVISAR.search(crudo)) or img in bloqueadas
                        n["revision"] += revisar
                        Aviso.objects.create(origen_ref=ref, **base,
                                             estado=Aviso.Estado.OCULTO if revisar else Aviso.Estado.ACTIVO)
                        n["creados"] += 1
                        por_tipo[tipo] = por_tipo.get(tipo, 0) + 1
                        continue
                    if img in bloqueadas and aviso.estado != Aviso.Estado.OCULTO:
                        aviso.estado = Aviso.Estado.OCULTO
                        aviso.save(update_fields=["estado"])
                    cambios = {k: v for k, v in base.items() if getattr(aviso, k) != v}
                    if not cambios:
                        n["sin_cambios"] += 1
                        continue
                    for k, v in cambios.items():  # no cambia su estado: si moderación lo ocultó, sigue oculto
                        setattr(aviso, k, v)
                    aviso.save()
                    n["actualizados"] += 1
        etiquetas = dict(Aviso.Tipo.choices)
        detalle = ", ".join(f"{etiquetas[t]} {c}" for t, c in sorted(por_tipo.items(), key=lambda x: -x[1])) or "ninguno"
        self.stdout.write(self.style.SUCCESS(
            f"Leads a Avisos: creados {n['creados']} ({detalle}; {n['revision']} para revisar en el admin), actualizados "
            f"{n['actualizados']}, sin cambios {n['sin_cambios']}, repetidos {n['repetidos']}, ya eran «Busco personal» "
            f"{n['personal']}, sin fecha {n['sin_fecha']}"))
