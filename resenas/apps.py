from django.apps import AppConfig


class ResenasConfig(AppConfig):
    name = "resenas"
    verbose_name = "Reseñas"

    def ready(self):
        from . import signals  # noqa: F401
