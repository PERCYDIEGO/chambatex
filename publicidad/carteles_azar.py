"""Cartel al azar para cada publicación (pedido de Percy, 08-11-2026).

Hay una carpeta de carteles por público:
  personal -> D:/proyectos/hipertex/hipertex-anuncios/anuncios          (avisos para reclutar personal)
  clientes -> D:/proyectos/hipertex/hipertex-anuncios-servicios         (avisos para buscar servicios/clientes)

Cada vez que se publica una campaña cuyo cartel es de esas carpetas (o ya no existe),
se elige uno al azar de la carpeta de su público. Para agregar o quitar un cartel basta
con poner o borrar la imagen en la carpeta. Las campañas con fotos propias (destajo, etc.)
no se tocan.

hipertex-avisos/mensajes_wa.py y hipertex-videos/cartel_a_video.py usan la misma regla:
si cambias las carpetas aquí, cámbialas allá.
"""

from __future__ import annotations

import random
from pathlib import Path

PROYECTOS = Path(__file__).resolve().parent.parent
CARPETAS = {
    "personal": PROYECTOS / "hipertex-anuncios" / "anuncios",
    "clientes": PROYECTOS / "hipertex-anuncios-servicios",
}
EXT = {".png", ".jpg", ".jpeg"}
TIPOS_CLIENTES = {"servicios", "clientes", "cliente"}


def publico(campana: dict) -> str:
    """'clientes' o 'personal' (mismo criterio que publicar.tipo_publico)."""
    return "clientes" if str(campana.get("tipo", "personal")).strip().lower() in TIPOS_CLIENTES else "personal"


def carteles(tipo: str) -> list[Path]:
    carpeta = CARPETAS.get(tipo)
    if not carpeta or not carpeta.is_dir():
        return []
    return sorted(p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in EXT)


def es_cartel(ruta: str | Path) -> bool:
    try:
        padre = Path(ruta).resolve().parent
    except OSError:
        return False
    return any(padre == c.resolve() for c in CARPETAS.values())


def al_azar(tipo: str) -> str:
    lista = carteles(tipo)
    return str(random.choice(lista)) if lista else ""


def imagenes_campana(campana: dict) -> list[str]:
    """Fotos para publicar esta vez: un cartel al azar de su público, o las fotos propias de la campaña."""
    fotos = [str(f) for f in (campana.get("imagenes") or []) if str(f).strip()]
    if not fotos and campana.get("imagen"):
        fotos = [str(campana["imagen"])]
    # "cartel": "fijo" (Percy 12-11-2026): la campaña lleva siempre su cartel, aunque esté en la carpeta
    # de carteles (p. ej. "Taller busca experto" para personal-experto-damas). Sigue también en el azar de las demás.
    if str(campana.get("cartel", "")).lower() == "fijo":
        propias = [f for f in fotos if Path(f).is_file()]
        if propias:
            return propias
    if not fotos or all(es_cartel(f) or not Path(f).is_file() for f in fotos):
        elegido = al_azar(publico(campana))
        if elegido:
            return [elegido]
        return [f for f in fotos if Path(f).is_file()]
    return fotos


def vigentes(fotos: list[str], campana: dict) -> list[str]:
    """Justo antes de publicar: si algún archivo del plan ya no existe (p. ej. se renombró un cartel
    mientras corría la tanda; pasó el 08-11-2026 y fallaron 44 grupos), se vuelve a elegir al azar."""
    if fotos and all(Path(f).is_file() for f in fotos):
        return fotos
    nuevas = imagenes_campana(campana)
    return nuevas if nuevas else [f for f in fotos if Path(f).is_file()]
