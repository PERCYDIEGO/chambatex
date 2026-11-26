import json
import os
import urllib.request

from django.conf import settings
from django.db import transaction
from django.urls import NoReverseMatch, reverse


def enlace_admin(app_label, modelo, pk):
    try:
        ruta = reverse(f"admin:{app_label}_{modelo}_change", args=[pk])
    except NoReverseMatch:
        ruta = f"/admin/{app_label}/{modelo}/{pk}/change/"
    base = (getattr(settings, "SITIO_URL", "") or "").rstrip("/")
    if getattr(settings, "EN_VERCEL", False):
        host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
        if host:
            base = f"https://{host}"
    return f"{base or 'http://127.0.0.1:8100'}{ruta}"


def avisar_telegram(texto: str) -> bool:
    """Aviso opcional al equipo (sin celulares ni datos personales). Si no hay token, no hace nada."""
    token = getattr(settings, "TELEGRAM_TOKEN", "")
    chat = getattr(settings, "TELEGRAM_CHAT_ID", "")
    if not token or not chat or not texto:
        return False
    try:
        datos = json.dumps({"chat_id": chat, "text": texto[:3800]}).encode("utf-8")
        peticion = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", datos,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(peticion, timeout=8) as respuesta:
            if respuesta.status == 200:
                print("aviso Telegram enviado")
            else:
                print(f"aviso Telegram HTTP {respuesta.status}")
            return respuesta.status == 200
    except Exception as error:
        print(f"aviso Telegram falló: {type(error).__name__}")
        return False


def avisar_cuenta_nueva(sender, instance, created, **kwargs):
    if not created:
        return
    rol = instance.get_rol_display() if hasattr(instance, "get_rol_display") else getattr(instance, "rol", "")
    texto = (
        "Nueva cuenta creada en ChambaTex\n"
        f"Cuenta #{instance.pk} · rol: {rol}\n"
        f"Ver en el panel: {enlace_admin('cuentas', 'usuario', instance.pk)}"
    )
    transaction.on_commit(lambda: avisar_telegram(texto))
