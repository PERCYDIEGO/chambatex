"""Publicador de ChambaTex para Facebook: carga config, grupos, plantillas y envía."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hx_json  # noqa: E402

PROYECTO = Path(__file__).resolve().parent.parent
PUBLICIDAD = PROYECTO / "publicidad"
CONFIG = PUBLICIDAD / "config.json"
GRUPOS = PUBLICIDAD / "grupos_facebook.json"


def cargar_config() -> dict:
    with CONFIG.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def cargar_grupos(cfg: dict) -> list[dict]:
    """Lee grupos de Facebook desde config o archivo dedicado."""
    grupos_archivo = PUBLICIDAD / "grupos_facebook.json"
    if grupos_archivo.exists():
        try:
            with grupos_archivo.open("r", encoding="utf-8-sig") as f:
                datos = json.load(f)
            return datos if isinstance(datos, list) else datos.get("grupos", [])
        except (json.JSONDecodeError, OSError):
            pass
    return []


def armar_plan(campanas: list[dict], cfg: dict, grupos_filtrados: set[str] | None = None) -> list[dict]:
    """Arma el plan de envíos: un item por grupo de Facebook."""
    grupos = cargar_grupos(cfg)
    plan: list[dict] = []
    for g in grupos:
        nombre = g.get("nombre", "")
        url = g.get("url", "")
        if grupos_filtrados and nombre not in grupos_filtrados:
            continue
        plan.append({
            "grupo": nombre,
            "clave": nombre,
            "codigo": nombre,
            "url": url,
            "campana": campanas[0] if campanas else {},
        })
    return plan


def tipo_publico(camp: dict) -> str:
    """Devuelve el tipo de público de una campaña (clientes, personal, etc.)."""
    datos = camp.get("datos") or {}
    return datos.get("tipo", "clientes")


def imagenes_de(camp: dict) -> list[str]:
    """Devuelve las rutas de imágenes de una campaña."""
    return camp.get("imagenes") or []


def mostrar_plan(plan: list[dict]) -> None:
    print(f"  {len(plan)} grupos en el plan de Facebook.")
    for item in plan:
        # El monitor reconoce una simulación correcta por este «  ->  ».
        print(f"    {item['campana'].get('id', '')}  ->  {item['grupo']}")
