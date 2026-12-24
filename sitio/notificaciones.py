import json
import os
import urllib.request

from django.conf import settings
from django.db import transaction
from django.urls import NoReverseMatch, reverse


def url_absoluta(ruta):
    base = (getattr(settings, "SITIO_URL", "") or "").rstrip("/")
    if getattr(settings, "EN_VERCEL", False):
        host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
        if host:
            base = f"https://{host}"
    return f"{base or 'http://127.0.0.1:8100'}{ruta}"


def enlace_admin(app_label, modelo, pk):
    try:
        ruta = reverse(f"admin:{app_label}_{modelo}_change", args=[pk])
    except NoReverseMatch:
        ruta = f"/admin/{app_label}/{modelo}/{pk}/change/"
    return url_absoluta(ruta)


def avisar_telegram(texto: str, boton: tuple | None = None, html: bool = False) -> bool:
    """Aviso opcional al equipo (sin celulares ni datos personales). Si no hay token, no hace nada.

    html=True: el texto lleva <b>…</b>. boton=(etiqueta, url): botón bajo el mensaje; solo se pone si la URL es
    https (Telegram rechaza el mensaje entero con un enlace a 127.0.0.1)."""
    token = getattr(settings, "TELEGRAM_TOKEN", "")
    chat = getattr(settings, "TELEGRAM_CHAT_ID", "")
    if not token or not chat or not texto:
        return False
    try:
        cuerpo = {"chat_id": chat, "text": texto[:3800], "disable_web_page_preview": True}
        if html:
            cuerpo["parse_mode"] = "HTML"
        if boton and str(boton[1]).startswith("https://"):
            cuerpo["reply_markup"] = {"inline_keyboard": [[{"text": boton[0], "url": boton[1]}]]}
        datos = json.dumps(cuerpo).encode("utf-8")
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


ICONO_ROL = {"taller": "🏭", "maquinista": "🧵", "proveedor": "🧰", "tienda": "🏪", "marca": "👗",
             "cliente": "💰", "particular": "🛒"}


def _ahora_texto() -> str:
    from django.utils import timezone
    return timezone.localtime().strftime("Hoy %H:%M")


def avisar_cuenta_nueva(sender, instance, created, **kwargs):
    """Tarjeta de cuenta nueva (Percy 14-12-2026: más clara, con botón al panel). Sin celular ni nombre."""
    if not created:
        return
    import html as _html
    rol_clave = getattr(instance, "rol", "")
    rol = instance.get_rol_display() if hasattr(instance, "get_rol_display") else rol_clave
    icono = ICONO_ROL.get(rol_clave, "👤")
    enlace = enlace_admin("cuentas", "usuario", instance.pk)
    texto = (
        "🎉 <b>Cuenta nueva en ChambaTex</b>\n"
        f"{icono} <b>{_html.escape(str(rol).split(':')[0])}</b> · cuenta #{instance.pk}\n"
        f"🕒 {_ahora_texto()}\n"
        f"<a href=\"{_html.escape(enlace)}\">Abrir en el panel</a>"
    )
    transaction.on_commit(lambda: avisar_telegram(texto, boton=("Abrir en el panel", enlace), html=True))
