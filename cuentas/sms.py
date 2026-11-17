"""Envío de SMS. Para cambiar de proveedor basta con otra clase y SMS_BACKEND."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger("chambatex.sms")


class ConsolaSMS:
    """Desarrollo: escribe el mensaje en la consola del servidor."""

    def enviar(self, celular: str, texto: str) -> None:
        log.info("SMS a %s: %s", celular, texto)


def enviar(celular: str, texto: str) -> None:
    import_string(settings.SMS_BACKEND)().enviar(celular, texto)
