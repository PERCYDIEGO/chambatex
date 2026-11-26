from django.apps import AppConfig
from django.db.models.signals import post_save


class SitioConfig(AppConfig):
    name = "sitio"
    verbose_name = "Ajustes del sitio"

    def ready(self):
        from django.contrib.auth import get_user_model

        from .notificaciones import avisar_cuenta_nueva
        post_save.connect(avisar_cuenta_nueva, sender=get_user_model(),
                          dispatch_uid="sitio.cuenta_nueva_telegram")
