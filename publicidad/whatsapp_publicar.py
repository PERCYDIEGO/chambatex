"""Publica los anuncios de ChambaTex en grupos de WhatsApp (lista manual).

Uso:
    python whatsapp_publicar.py --simular                 # muestra el plan, no envia nada
    python whatsapp_publicar.py                           # publica
    python whatsapp_publicar.py --campana servicios-confeccion
    python whatsapp_publicar.py --grupos "AbCd...,Costureras SJL"

Ritmo por defecto: 5 grupos por dia y 10 a 15 minutos entre grupos.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import carteles_azar
import plantillas
import whatsapp_estado
from whatsapp_bot import clave_de, codigo_de

RAIZ = Path(__file__).resolve().parent.parent
CAMPANAS = RAIZ / "publicidad" / "campanas_video"
GRUPOS = RAIZ / "publicidad" / "grupos_whatsapp.json"


def cargar_config() -> dict:
    with (RAIZ / "publicidad" / "config.json").open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def cargar_campanas() -> list[dict]:
    if not CAMPANAS.exists():
        return []
    salida = []
    for archivo in sorted(CAMPANAS.glob("*.json")):
        try:
            with archivo.open("r", encoding="utf-8-sig") as f:
                datos = json.load(f)
            datos.setdefault("id", archivo.stem)
            datos.setdefault("grupos_whatsapp", [])
            salida.append(datos)
        except (json.JSONDecodeError, OSError) as exc:
            print(f"  [aviso] no se pudo leer {archivo.name}: {exc}")
    return salida


def cargar_grupos(config: dict | None = None) -> list[dict]:
    """Lee grupos desde grupos_whatsapp.json si existe; si no, devuelve []."""
    config = config or cargar_config()
    if not GRUPOS.exists():
        return []
    try:
        with GRUPOS.open("r", encoding="utf-8-sig") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) else datos.get("grupos", [])
    except (json.JSONDecodeError, OSError):
        return []


def armar_plan(campanas: list[dict], cfg: dict, grupos_filtrados: set[str] | None = None) -> list[dict]:
    """Arma el plan de envíos: un item por grupo de WhatsApp."""
    grupos = cargar_grupos(cfg)
    plan: list[dict] = []
    for g in grupos:
        nombre = g.get("nombre", "")
        clave = clave_de(nombre)
        codigo = codigo_de(nombre)
        if grupos_filtrados and nombre not in grupos_filtrados and clave not in grupos_filtrados:
            continue
        plan.append({
            "grupo": nombre,
            "clave": clave,
            "codigo": codigo,
            "url": g.get("url", ""),
            "campana": campanas[0] if campanas else {},
        })
    return plan


def mostrar_plan(plan: list[dict], cfg: dict) -> None:
    print(f"  {len(plan)} grupos en el plan de WhatsApp.")
    for item in plan:
        print(f"    - {item['grupo']}")


def adjuntos_whatsapp(camp: dict) -> list[str]:
    """Devuelve las rutas de imágenes adjuntas para WhatsApp."""
    rutas = camp.get("imagenes") or []
    return [str(r) for r in rutas if r]


def esperar(min_seg: int, max_seg: int) -> None:
    """Espera un tiempo aleatorio entre mensajes para no saturar WhatsApp."""
    import random
    seg = random.randint(int(min_seg), int(max_seg))
    print(f"  Esperando {seg} s antes del siguiente grupo...")
    time.sleep(seg)
