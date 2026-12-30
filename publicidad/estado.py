"""Control de envios en Facebook: evita repetir grupo, respeta el tope diario y deja historial."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ARCHIVO = RAIZ / "estado.json"


def _vacio() -> dict:
    return {"enviados": []}


def cargar() -> dict:
    if not ARCHIVO.exists():
        return _vacio()
    try:
        with ARCHIVO.open("r", encoding="utf-8-sig") as f:
            datos = json.load(f)
    except (json.JSONDecodeError, OSError):
        return _vacio()
    if not isinstance(datos, dict) or "enviados" not in datos:
        return _vacio()
    return datos


def guardar(datos: dict) -> None:
    """Escribe primero un temporal y lo reemplaza: el plan nunca lee un JSON a medias."""
    temporal = ARCHIVO.with_name(f"{ARCHIVO.name}.{os.getpid()}.tmp")
    try:
        with temporal.open("w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
        temporal.replace(ARCHIVO)
    finally:
        try:
            temporal.unlink()
        except OSError:
            pass


def hoy() -> str:
    return date.today().isoformat()


TIPOS_CLIENTES = ("servicios", "clientes", "cliente")


def tipo_campana(campana: str) -> str:
    """clientes o personal. Sirve tambien para el historial viejo, que no guardaba el tipo."""
    base = str(campana or "").strip().lower()
    return "clientes" if base.startswith(tuple(f"{t}-" for t in TIPOS_CLIENTES)) else "personal"


def envios_hoy(tipo: str | None = None) -> int:
    """Envios correctos de hoy. Con tipo, solo los de ese publico (clientes o personal)."""
    total = 0
    for e in cargar()["enviados"]:
        if e.get("fecha") != hoy() or not e.get("ok"):
            continue
        if tipo is None:
            total += 1
            continue
        guardado = e.get("tipo") or tipo_campana(e.get("campana", ""))
        if guardado == tipo:
            total += 1
    return total


def ya_enviado(campana: str, grupo: str) -> bool:
    """True si ya se publico con exito en ese grupo (los intentos fallidos no cuentan)."""
    return any(
        e.get("grupo") == grupo and e.get("campana") == campana and e.get("ok")
        for e in cargar()["enviados"]
    )


def dias_desde_ultimo(grupo: str) -> int | None:
    ultimo = None
    for e in cargar()["enviados"]:
        if e.get("grupo") == grupo and e.get("ok"):
            fecha = e.get("fecha", "")
            if ultimo is None or fecha > ultimo:
                ultimo = fecha
    if ultimo is None:
        return None
    try:
        d = date.fromisoformat(ultimo)
    except ValueError:
        return None
    return (date.today() - d).days


def registrar(campana: str, grupo: str, ok: bool, detalle: str = "", tipo: str = "") -> None:
    datos = cargar()
    ahora = datetime.now()
    datos["enviados"].append(
        {
            "campana": campana,
            "tipo": tipo or tipo_campana(campana),
            "grupo": grupo,
            "ok": ok,
            "detalle": detalle,
            "fecha": ahora.date().isoformat(),
            "hora": ahora.strftime("%H:%M"),
        }
    )
    guardar(datos)


def resumen() -> list[dict]:
    return sorted(cargar()["enviados"], key=lambda e: (e.get("fecha", ""), e.get("hora", "")))


# ------------------------------------------------- regla de Percy (04-11-2026), igual en las 3 redes
def _tipo(e: dict) -> str:
    return e.get("tipo") or tipo_campana(e.get("campana", ""))


def envios_hoy_grupo(grupo: str, tipo: str) -> int:
    """Anuncios correctos de ese tipo (clientes/personal) que recibio hoy el grupo."""
    return sum(1 for e in cargar()["enviados"]
               if e.get("grupo") == grupo and e.get("ok") and e.get("fecha") == hoy() and _tipo(e) == tipo)


def horas_desde_ultimo(grupo: str) -> float | None:
    ultimo = None
    for e in cargar()["enviados"]:
        if e.get("grupo") == grupo and e.get("ok"):
            try:
                t = datetime.fromisoformat(f"{e.get('fecha')}T{e.get('hora', '00:00')}")
            except ValueError:
                continue
            if ultimo is None or t > ultimo:
                ultimo = t
    return None if ultimo is None else (datetime.now() - ultimo).total_seconds() / 3600


def dias_desde_campana(campana: str, grupo: str) -> int | None:
    fechas = [e.get("fecha", "") for e in cargar()["enviados"]
              if e.get("grupo") == grupo and e.get("campana") == campana and e.get("ok")]
    if not fechas:
        return None
    try:
        return (date.today() - date.fromisoformat(max(fechas))).days
    except ValueError:
        return None
