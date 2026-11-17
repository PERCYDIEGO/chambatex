from django.apps import AppConfig


class GuiaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "guia"
    verbose_name = "Información del rubro"

    def ready(self):
        from . import signals  # noqa: F401
