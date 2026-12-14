"""Qué le sirve a cada quien en «Para ti» (Percy 14-12-2026: «está mal filtrando lo que realmente debe de recomendar»).

Medido en producción ese día: 7 de 9 maquinistas sin oficio marcado veían todo; nadie ordenaba por zona; un aviso de
«costurero» salía a remalladoras porque la FICHA del taller lo decía; «rectero» no se reconocía; avisos repetidos.

Reglas:
- Oficio: manda lo que DICE el aviso. La ficha del taller solo cuenta si el texto no nombra ningún oficio.
- Orden: puntos por zona (la misma > la misma parte de Lima) y por prenda, menos medio punto por día de antigüedad.
- Repetidos: del mismo taller y los mismos oficios queda el más nuevo.
"""
import re

from django.utils import timezone


def plano(texto):
    return re.sub(r"[^a-z0-9ñ]+", " ", (texto or "").lower().translate(str.maketrans("áéíóúü", "aeiouu"))).strip()


# slug de Especialidad → cómo lo escriben en los grupos (sobre texto «plano»: minúsculas y sin tildes)
PATRONES_OFICIO = {slug: re.compile(p) for slug, p in {
    # «costurera» sola = recta; «costureros remalladores» es una remalladora, no dos oficios
    "rectista": r"\brect(?:a|as|ista|istas|er[oa]?s?)\b|\bcosturer[a-z]*\b(?! (?:s )?(?:remall|recubr|recubier))",
    "remalladora": r"\br?remall|\boverl?ock|\boverlok",
    "recubierto": r"\brecubr|\brecubier",
    "tapetera-collareta": r"\btapeter|\btapete\b|\bcollaret",
    "cortador": r"\bcortador|\b(?:personal|ayudante|operario) (?:de|para|en) (?:el )?(?:area de )?corte\b",
    "todista": r"\btodistas?\b|\bmaquinistas? complet|\btodas las maquinas\b",
    "ayudante-de-costura": r"\bayudant|\bhabilit",
    "planchador": r"\bplanchador|\b(?:personal|ayudante) (?:de|para) planch",
    "bordador": r"\bbordador(?:es)?\b",
    "encargado-de-taller": r"\bencargad[oa] de (?:taller|produccion|costura)|\bjef[ea] de taller|\bsupervisor",
    "control-de-calidad": r"\bcontrol de calidad\b",
    "muestrista": r"\bmuestrist",
}.items()}
TODISTA_SABE = {"rectista", "remalladora", "recubierto"}  # quien maneja todas las máquinas sirve para esos avisos


def patrones_de(slugs):
    """Oficios agregados desde el Admin que aún no tienen patrón: se buscan por el comienzo de su nombre."""
    nuevos = set(slugs) - set(PATRONES_OFICIO)
    if not nuevos:
        return {}
    from directorio.models import Especialidad
    raices = {s: plano(n)[:7] for s, n in Especialidad.objects.filter(slug__in=nuevos).values_list("slug", "nombre")}
    return {s: re.compile(rf"\b{re.escape(r)}") for s, r in raices.items() if len(r) >= 4}


def oficios_de_texto(texto, extra=None):
    """Slugs de los oficios que NOMBRA el texto del aviso."""
    t = plano(texto)
    return {slug for slug, rx in {**PATRONES_OFICIO, **(extra or {})}.items() if rx.search(t)}


def oficios_de_aviso(aviso, extra=None):
    """Los que nombra el aviso; si no nombra ninguno («Taller busca personal»), los que su ficha dice que busca."""
    nombrados = oficios_de_texto(f"{aviso.titulo} {aviso.detalle or ''}", extra)
    if nombrados or not aviso.perfil_id:
        return nombrados
    return {e.slug for e in aviso.perfil.busca_personal.all()}


def ampliar(slugs):
    """Un todista también sirve para los avisos de recta, remalladora y recubierto."""
    return set(slugs) | (TODISTA_SABE if "todista" in slugs else set())


def oficios_de_perfil(perfil):
    """Slugs de los oficios del maquinista (el principal y los otros)."""
    if not perfil:
        return set()
    slugs = {e.slug for e in perfil.otros_oficios.all()}
    if perfil.especialidad_id:
        slugs.add(perfil.especialidad.slug)
    return ampliar(slugs)


def _area(slug):
    from directorio.maquinas import AREAS
    return next((clave for clave, _, zonas in AREAS if slug in zonas), None)


def cercania(zona, mia):
    """2 = la misma zona, 1 = la misma parte de Lima (norte, sur, este, centro), 0 = otra o no se sabe."""
    if not zona or not mia:
        return 0
    if zona.pk == mia.pk or {zona.slug, mia.slug} == {"gamarra", "la-victoria"}:  # Gamarra queda en La Victoria
        return 2
    area = _area(mia.slug)
    return 1 if area and area == _area(zona.slug) else 0


def puntos(cerca, prenda, cuando):
    dias = max(0, (timezone.now() - cuando).total_seconds() / 86400)
    return cerca * 1.5 + (1 if prenda else 0) - dias * 0.5


def ordenar(items):
    """Primero lo que más le sirve; a igual puntaje, lo más nuevo."""
    return sorted(items, key=lambda i: (i["puntos"], i["cuando"]), reverse=True)


def zona_de(aviso):
    return aviso.zona or (aviso.perfil.zona if aviso.perfil_id else None)


def sin_repetidos(avisos):
    """Del mismo taller y los mismos oficios, solo el más nuevo (la lista llega del más nuevo al más viejo). También los
    que copian el mismo texto largo. «Se busca rectista» de dos talleres distintos NO es repetido."""
    vistos, salida = set(), []
    for a in avisos:
        llaves = set()
        if a.perfil_id:
            llaves.add((a.perfil_id, frozenset(oficios_de_aviso(a))))
        detalle = plano(a.detalle)
        if len(detalle) > 40:
            llaves.add(detalle[:90])
        if llaves & vistos:
            continue
        vistos |= llaves
        salida.append(a)
    return salida


# Lo que entra como «Ofrezco servicio» pero no es un taller ni un servicio (a un cliente no le sirve)
NO_ES_SERVICIO = re.compile(
    r"\bse venden?\b|\bvendo\b|\ben venta\b|\bmaquinas? (?:de coser|singer|industrial|recta|remalladora)|\bsinger\b|\bjuki\b|"
    r"\bsemi ?industrial\b|\bbusco (?:empleo|trabajo|chamba)\b|\bdestajer|\balgun(?:os)? taller|\bnecesito\b|"
    r"\bse (?:necesita|busca|requiere)|\baprende\b")


def es_servicio(aviso):
    return not NO_ES_SERVICIO.search(plano(aviso.titulo))
