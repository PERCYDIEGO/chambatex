"""Chat en tiempo real con Supabase Realtime (Broadcast), sin secreto JWT.

- Cada conversación tiene un canal con nombre imposible de adivinar (HMAC con SECRET_KEY).
- Django entrega ese nombre solo a los participantes (activa y sin bloqueo).
- Al guardar un mensaje, Django avisa por ese canal con la clave de servicio; el aviso NO lleva texto.
- El navegador, al recibir el aviso, pide los mensajes a Django (que revisa permisos). Si el canal cae, sondeo cada 5 s.
"""
import hashlib
import hmac
import json
import logging
import urllib.request

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Conversacion
from .servicios import hay_bloqueo

log = logging.getLogger(__name__)


def canal_de(conv_id) -> str:
    firma = hmac.new(settings.SECRET_KEY.encode(), f"chat-canal:{conv_id}".encode(), hashlib.sha256).hexdigest()[:32]
    return f"chat-{firma}"


def activo() -> bool:
    return bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and settings.SUPABASE_SERVICE_KEY)


def avisar(conv_id) -> bool:
    """Avisa a los navegadores abiertos que hay un mensaje nuevo. Si falla, el sondeo lo cubre."""
    if not activo():
        return False
    cuerpo = json.dumps({"messages": [{"topic": canal_de(conv_id), "event": "nuevo", "payload": {}, "private": False}]}).encode()
    req = urllib.request.Request(settings.SUPABASE_URL.rstrip("/") + "/realtime/v1/api/broadcast", data=cuerpo, method="POST",
                                 headers={"apikey": settings.SUPABASE_SERVICE_KEY, "Authorization": "Bearer " + settings.SUPABASE_SERVICE_KEY,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status in (200, 202)
    except Exception as e:  # noqa: BLE001 — nunca romper el envío del mensaje
        log.warning("chat realtime: no se pudo avisar (%s)", type(e).__name__)
        return False


@login_required
@require_GET
def realtime_token(request):
    if not activo():
        return JsonResponse({"ok": False, "error": "Realtime no configurado"}, status=503)
    conv_id = request.GET.get("conv") or ""
    conv = None
    if conv_id.isdigit():
        conv = Conversacion.objects.filter(pk=int(conv_id), activa=True, participantes__usuario=request.user).first()
    if not conv or hay_bloqueo(conv, request.user):
        return JsonResponse({"ok": False, "error": "No autorizado"}, status=403)
    resp = JsonResponse({"ok": True, "url": settings.SUPABASE_URL, "anon": settings.SUPABASE_ANON_KEY, "canal": canal_de(conv.pk)})
    resp["Cache-Control"] = "private, no-store"
    return resp
