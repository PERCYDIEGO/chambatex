from django.conf import settings
from django.http import HttpResponse

from .limites import excede, ip


class FrenoLoginAdmin:
    """Máximo 10 intentos de entrar al panel por IP cada 15 minutos (contra adivinar claves)."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.ruta = f"/{settings.ADMIN_RUTA}/login/"

    def __call__(self, request):
        if request.method == "POST" and request.path == self.ruta and excede(f"admin:{ip(request)}", 10, 900):
            return HttpResponse("Demasiados intentos. Espera 15 minutos.", status=429)
        return self.get_response(request)
