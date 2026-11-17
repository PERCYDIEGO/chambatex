from django.conf import settings

from .models import Configuracion


def sitio(request):
    return {"sitio": Configuracion.actual(), "modo_prueba": settings.MODO_PRUEBA}
