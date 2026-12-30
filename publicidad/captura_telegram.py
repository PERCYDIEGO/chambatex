"""Envía constancias de publicación a Telegram para ChambaTex (proyecto aparte de Hipertex).

Se usa SOLO cuando el publicador ya confirmó el envío. Nunca corta la tanda:
cualquier error se ignora y devuelve False.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
RED = {"facebook": "📘 Facebook", "whatsapp": "💬 WhatsApp", "tiktok": "🎵 TikTok"}
LOG_DIR = PROYECTO / "publicidad" / "logs" / "telegram"
LOG_DIR.mkdir(parents=True, exist_ok=True)
PENDIENTES = LOG_DIR / "pendientes_telegram.jsonl"


def _credenciales_chambatex() -> tuple[str, str] | None:
    """Lee TELEGRAM_TOKEN y OWNER_ID del .env del bot de ChambaTex."""
    env_path = PROYECTO / "telegram_bot" / ".env"
    try:
        env = {}
        for linea in env_path.read_text(encoding="utf-8-sig").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                k, v = linea.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        return None
    token, chat_id = env.get("TELEGRAM_TOKEN"), env.get("OWNER_ID")
    return (token, chat_id) if token and chat_id else None


def _slug(texto: str) -> str:
    import re
    return re.sub(r"[^\w-]+", "_", texto, flags=re.UNICODE).strip("_")[:50] or "grupo"


def capturar(page, red: str, grupo: str) -> Path | None:
    """Guarda lo que se ve en el navegador en logs/capturas/<fecha>/."""
    try:
        carpeta = PROYECTO / "publicidad" / "logs" / "capturas" / f"{datetime.now():%Y-%m-%d}"
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / f"{red}_{datetime.now():%H%M%S}_{_slug(grupo)}.png"
        page.screenshot(path=str(ruta), full_page=False)
        return ruta
    except Exception:  # noqa: BLE001
        return None


def _credenciales(bot: str = "chambatex") -> tuple[str, str] | None:
    return _credenciales_chambatex()


def _enviar_texto_telegram(token: str, chat_id: str, texto: str) -> bool:
    import urllib.request
    import urllib.parse
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def _enviar_foto_telegram(token: str, chat_id: str, ruta: Path, caption: str) -> bool:
    import urllib.request
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    try:
        # Multipart simple sin librerías externas
        boundary = "----TelegramBoundary"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="caption"\r\n\r\n{caption}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="photo"; filename="{ruta.name}"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + ruta.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def _cola_pendiente(texto: str, ruta: Path | None = None) -> None:
    """Guarda en cola para reenviar si Telegram no responde."""
    entrada = {"texto": texto, "hora": datetime.now().isoformat(), "ruta": str(ruta) if ruta else None}
    with PENDIENTES.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")


def enviar_texto(texto: str, bot: str = "chambatex") -> bool:
    """Envía un texto a Telegram (bot de ChambaTex). Nunca lanza excepción."""
    try:
        creds = _credenciales(bot)
        if not creds:
            print(f"[telegram omitido] sin credenciales: {texto[:80]}")
            return False
        token, chat_id = creds
        if _enviar_texto_telegram(token, chat_id, texto):
            return True
    except Exception as exc:  # noqa: BLE001
        print(f"[telegram error] {exc}")
    _cola_pendiente(texto)
    return False


def enviar_foto(ruta: Path, caption: str, bot: str = "chambatex") -> bool:
    """Envía una foto a Telegram (bot de ChambaTex)."""
    try:
        creds = _credenciales(bot)
        if not creds:
            return False
        token, chat_id = creds
        return _enviar_foto_telegram(token, chat_id, ruta, caption)
    except Exception as exc:  # noqa: BLE001
        print(f"[telegram foto error] {exc}")
    return False


def avisar_publicado(page, red: str, grupo: str, campana: str, detalle: str,
                     texto: str = "", motivo: str = "") -> None:
    """Envía a Telegram la constancia de que se publicó en un grupo.

    Captura la pantalla y envía texto + motivo. Nunca corta la tanda.
    """
    try:
        # Solo es «Publicado» si se vio la publicación; sin ella no hay foto que sirva de prueba.
        visto = "sin confirmar" not in detalle and "sin foto" not in detalle
        titulo = "⏳ Enviado, falta que lo apruebe el admin de" if "pendiente" in detalle else (
            "✅ Publicado en" if visto else "⚠️ Enviado SIN CONFIRMAR en")
        partes = [f"{titulo} {RED.get(red, red)}: {grupo}"]
        if motivo:
            partes.append(f"\n{motivo}")
        if texto:
            partes.append(f"\n📝 {texto[:200]}")
        partes.append(f"\n📊 {detalle}")
        mensaje = "\n".join(partes)
        ruta = capturar(page, red, grupo) if page and visto else None
        if not (ruta and enviar_foto(ruta, mensaje)) and not enviar_texto(mensaje):
            print("      [aviso] la constancia no llegó a Telegram")
    except Exception as exc:  # noqa: BLE001 - nunca corta la tanda
        print(f"      [aviso] la constancia no llegó a Telegram: {exc}")
