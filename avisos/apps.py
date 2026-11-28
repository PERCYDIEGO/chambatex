from django.apps import AppConfig


class AvisosConfig(AppConfig):
    name = "avisos"
    verbose_name = "Avisos y planes"

    def ready(self):
        from . import signals  # noqa: F401  avisos en espera se publican al confirmar el celular
