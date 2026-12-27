"""Módulo de pesos/frecuencia para la publicidad de ChambaTex.

Da soporte a:
- vector de pesos por red (suma 1.0),
- tope de publicaciones por video por red,
- selección aleatoria ponderada.

Uso:
    from publicidad.pesos import cargar_pesos, elegir_video, guardar_estado, cargar_estado
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "pesos.json"
ESTADO_PATH = BASE_DIR / "publicacion_estado.json"

try:
    LIMA = ZoneInfo("America/Lima")
except ZoneInfoNotFoundError:
    # Windows sin tzdata: Lima usa UTC-5 todo el año.
    LIMA = timezone(timedelta(hours=-5), "America/Lima")


def dia_en_lima(momento: datetime | None = None) -> str:
    return (momento or datetime.now(timezone.utc)).astimezone(LIMA).date().isoformat()


def cargar_datos() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as archivo:
        return json.load(archivo)


def cargar_videos() -> list[dict]:
    datos = cargar_datos()
    return datos.get("videos", [])


def normalizar_pesos(valores: dict[str, float]) -> dict[str, float]:
    total = sum(valores.values())
    if total <= 0:
        total = float(len(valores))
    return {clave: valor / total for clave, valor in valores.items()}


def cargar_pesos() -> dict[str, dict[str, float]]:
    """
    Devuelve:
        {
          "telegram": {"v1": 0.2, "v2": 0.2, ...},
          "facebook": {"v1": 0.2, ...},
          ...
        }
    """
    datos = cargar_datos()
    videos = cargar_videos()
    ids = [video["id"] for video in videos]
    if not ids:
        raise ValueError("pesos.json no tiene la lista de videos")

    salida: dict[str, dict[str, float]] = {}
    para_red = datos.get("frecuencia", {})
    for red, raw in datos.get("pesos", {}).items():
        if red not in para_red:
            raise ValueError(f"faltan la frecuencia para la red {red}")
        if isinstance(raw, dict):
            pesos = {vid: float(peso) for vid, peso in raw.items()}
        elif isinstance(raw, (list, tuple)):
            pesos = {vid: float(valor) for vid, valor in zip(ids, raw)}
        else:
            raise TypeError(f"pesos[{red!r}] debe ser lista/diccionario")
        if len(pesos) != len(ids):
            raise ValueError(f"pesos[{red!r}] no coincide con la cantidad de videos")
        salida[red] = normalizar_pesos(pesos)
    return salida


def cargar_estado() -> dict:
    if not ESTADO_PATH.exists():
        return {}
    try:
        with ESTADO_PATH.open(encoding="utf-8") as archivo:
            estado = json.load(archivo)
        if not isinstance(estado, dict):
            return {}
        return estado
    except (OSError, ValueError):
        return {}


def guardar_estado(estado: dict) -> None:
    temporal = ESTADO_PATH.with_suffix(".tmp")
    with temporal.open("w", encoding="utf-8") as archivo:
        json.dump(estado, archivo, ensure_ascii=False, indent=2)
    temporal.replace(ESTADO_PATH)


def conteo_por_video(estado: dict, red: str) -> dict[str, int]:
    """Cuántas veces se publicó hoy cada video en una red."""
    if estado.get("dia") != dia_en_lima():
        return {}
    return {video_id: int(dato.get("conteo", 0)) if isinstance(dato, dict) else int(dato)
            for video_id, dato in estado.get(red, {}).items()}


def elegir_video(
    pesos: dict[str, float],
    estado: dict,
    red: str,
    *,
    tope: int = 3,
    rng: random.Random | None = None,
    tema_video: str | None = None,
) -> str:
    """Elige el video a publicar.

    Si `tema_video` viene (porque un mensaje del grupo coincide con un video) y ese
    video todavía no llegó al tope en esa red, se usa ese. Si no, se elige al azar
    respetando los pesos y saltando los que llegaron al tope.
    """
    rng = rng or random
    if tema_video in pesos and puedo_publicar(estado, video_id=tema_video, red=red, tope=tope):
        return tema_video
    # Percy 08-12-2026: si el grupo NO habla de un tema de los otros videos, va la presentación general
    # (el video «por_defecto» de pesos.json), sin tope: es el video de siempre para grupos sin tema.
    defecto = video_por_defecto()
    if tema_video is None and defecto in pesos:
        return defecto
    # el grupo SÍ tiene tema pero su video llegó al tope: al azar entre los videos de tema (no la presentación,
    # que con conteo 0 se llevaría todos los grupos con tema)
    pesos = {v: p for v, p in pesos.items() if v != defecto or tema_video is None} or pesos
    candidatos = [v for v in pesos if puedo_publicar(estado, video_id=v, red=red, tope=tope)]
    if not candidatos:
        candidatos = list(pesos)
    valores = [pesos[v] for v in candidatos]
    if sum(valores) <= 0:
        return rng.choice(candidatos)
    return rng.choices(candidatos, weights=valores, k=1)[0]


def video_por_defecto(videos: list[dict] | None = None) -> str | None:
    """Id del video general (el que tiene "por_defecto": true en pesos.json), o None."""
    try:
        videos = videos if videos is not None else cargar_videos()
    except (OSError, ValueError):
        return None
    return next((v.get("id") for v in videos if v.get("por_defecto")), None)


def _sin_acentos(texto: str) -> str:
    import unicodedata
    normal = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in normal if not unicodedata.combining(c))


def video_por_tema(textos, videos: list[dict] | None = None) -> str | None:
    """Devuelve el video cuyo tema aparezca más en los mensajes del grupo.

    `textos` puede ser un texto o una lista de textos. Si ningún tema coincide,
    devuelve None (y el llamador cae al peso aleatorio).
    """
    if isinstance(textos, str):
        textos = [textos]
    blob = _sin_acentos(" \n ".join(t for t in textos if t))
    if not blob.strip():
        return None
    videos = videos if videos is not None else cargar_videos()
    mejor_id, mejor_puntos = None, 0
    for video in videos:
        # Una frase pesa por sus palabras: «vendo remalladora» (2) gana a «remalladora» (1).
        puntos = sum(len(tema.split()) for tema in video.get("temas", []) if _sin_acentos(tema) in blob)
        if puntos > mejor_puntos:
            mejor_id, mejor_puntos = video.get("id"), puntos
    return mejor_id


def explicar_tema(textos, videos: list[dict] | None = None) -> dict:
    """Por qué un grupo cae en un video: {video, frases (las que coincidieron), ejemplo
    (el mensaje más reciente que las contiene)}. Vacío si no hay tema."""
    if isinstance(textos, str):
        textos = [textos]
    textos = [t for t in textos if t and str(t).strip()]
    videos = videos if videos is not None else cargar_videos()
    elegido = video_por_tema(textos, videos)
    if not elegido:
        return {}
    video = next(v for v in videos if v.get("id") == elegido)
    temas = [t for t in video.get("temas", []) if _sin_acentos(t) in _sin_acentos(" \n ".join(textos))]
    # quitar frases contenidas en otra más larga («remallador» dentro de «necesito remallador»)
    temas = [t for t in temas if not any(t != o and _sin_acentos(t) in _sin_acentos(o) for o in temas)]
    ejemplo = ""
    for texto in reversed(textos):
        if any(_sin_acentos(t) in _sin_acentos(texto) for t in temas):
            ejemplo = " ".join(str(texto).split())
            break
    return {"video": elegido, "frases": temas[:4], "ejemplo": ejemplo[:140]}


def mensaje_de_video(video_id: str, videos: list[dict] | None = None) -> str:
    """Texto de publicación asociado al video elegido."""
    videos = videos if videos is not None else cargar_videos()
    for video in videos:
        if video.get("id") == video_id:
            return video.get("mensaje", "")
    return ""


def elegir_video_para_textos(
    textos,
    pesos: dict[str, float],
    estado: dict,
    red: str,
    *,
    tope: int = 3,
    rng: random.Random | None = None,
    videos: list[dict] | None = None,
) -> str:
    """Elige el video para un grupo: primero por el tema de sus mensajes recientes;
    si no hay tema (o ese video ya llegó al tope), cae al azar ponderado."""
    videos = videos if videos is not None else cargar_videos()
    tema = video_por_tema(textos, videos)
    return elegir_video(pesos, estado, red, tope=tope, rng=rng, tema_video=tema)



def puedo_publicar(
    estado: dict,
    *,
    video_id: str,
    red: str,
    tope: int = 3,
) -> bool:
    return conteo_por_video(estado, red).get(video_id, 0) < tope


def sumar_publicacion(estado: dict, *, video_id: str, red: str) -> dict:
    ultima = ahora_iso()
    dia = dia_en_lima(datetime.fromisoformat(ultima))
    if estado.get("dia") != dia:
        estado.clear()
        estado["dia"] = dia
    grupo = estado.setdefault(red, {})
    actual = grupo.setdefault(video_id, {"conteo": 0, "ultima": None})
    if not isinstance(actual, dict):
        actual = grupo[video_id] = {"conteo": int(actual), "ultima": None}
    actual["conteo"] = int(actual.get("conteo", 0)) + 1
    actual["ultima"] = ultima
    return actual


def registrar_publicacion(estado: dict, *, video_id: str, red: str) -> dict:
    # WhatsApp y Facebook publican en paralelo (dos procesos): se relee el archivo antes
    # de sumar para no pisar lo que registró el otro, y se refresca el dict en memoria.
    fresco = cargar_estado()
    actual = sumar_publicacion(fresco, video_id=video_id, red=red)
    guardar_estado(fresco)
    estado.clear()
    estado.update(fresco)
    return actual


def ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
