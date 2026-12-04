"""Avisos de «Para ti» por WhatsApp Cloud API de Meta (council 03-12-2026: el único canal que llega sin ajustes del celular).

Solo corre en la PC (comando «novedades»). Necesita en .env.nube:
    WHATSAPP_TOKEN, WHATSAPP_PHONE_ID      (los mismos de «Alerta al toque», avisos/alertas.py)
    WHATSAPP_PLANTILLA_NOVEDADES           plantilla de UTILIDAD aprobada con 3 variables: {{1}} nombre, {{2}} novedad, {{3}} enlace
Pasos en docs/WHATSAPP_AVISOS.md. Sin credenciales no envía nada (las cuentas igual dan su permiso desde ya).
El celular nunca sale en el HTML ni en Telegram.
"""
import json
import os
import urllib.request


def listo() -> bool:
    return all(os.environ.get(k) for k in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID", "WHATSAPP_PLANTILLA_NOVEDADES"))


def enviar_plantilla(celular: str, variables: list[str]) -> bool:
    if not (listo() and celular):
        return False
    cuerpo = {"messaging_product": "whatsapp", "to": f"51{celular}", "type": "template",
              "template": {"name": os.environ["WHATSAPP_PLANTILLA_NOVEDADES"], "language": {"code": "es"},
                           "components": [{"type": "body", "parameters": [
                               {"type": "text", "text": str(v)[:200]} for v in variables]}]}}
    try:
        req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{os.environ['WHATSAPP_PHONE_ID']}/messages",
                                     json.dumps(cuerpo).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False
