from django.apps import AppConfig


class CuentasConfig(AppConfig):
    name = "cuentas"
    verbose_name = "Cuentas del panel"

    def ready(self):
        from sitio.destacado_admin import conectar

        conectar()
