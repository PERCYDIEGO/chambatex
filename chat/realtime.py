import base64, hashlib, hmac, json, time
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Participante


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@login_required
@require_GET
def realtime_token(request):
    secret = settings.SUPABASE_JWT_SECRET
    if not secret or not settings.SUPABASE_URL:
        return JsonResponse({"ok": False, "error": "Realtime no configurado"}, status=503)
    conv_id = request.GET.get("conv")
    if not conv_id or not Participante.objects.filter(conversacion_id=conv_id, usuario=request.user).exists():
        return JsonResponse({"ok": False, "error": "No autorizado"}, status=403)
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "role": "authenticated",
        "aud": "authenticated",
        "exp": now + 3600,
        "iat": now,
        "sub": str(request.user.id),
        "django_user_id": str(request.user.id),
        "chat_conv_id": str(conv_id),
    }
    signing = f"{_b64url(json.dumps(header,separators=(',',':')).encode())}.{_b64url(json.dumps(payload,separators=(',',':')).encode())}"
    sig = hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()
    token = f"{signing}.{_b64url(sig)}"
    return JsonResponse({"ok": True, "token": token, "url": settings.SUPABASE_URL, "anon": settings.SUPABASE_ANON_KEY})
