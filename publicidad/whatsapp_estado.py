"""Control de envios en WhatsApp para ChambaTex: evita repetir grupo, respeta el tope diario y deja historial."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ARCHIVO = RAIZ / "estado_whatsapp.json"

# Cache de tipos de campaña por id de campana (para no recalcular en cada envío)
_TIPOS_CACHE: dict = {}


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
    import os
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


def registrar(campana: str, grupo: str, ok: bool, detalle: str = "", codigo: str = "") -> None:
    datos = cargar()
    ahora = datetime.now()
    datos["enviados"].append(
        {
            "campana": campana,
            "grupo": grupo,
            "ok": ok,
            "detalle": detalle,
            "codigo": codigo,
            "fecha": ahora.date().isoformat(),
            "hora": ahora.strftime("%H:%M"),
        }
    )
    guardar(datos)
