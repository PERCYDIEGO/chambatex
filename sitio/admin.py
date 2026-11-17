from django.contrib import admin

from .models import Configuracion


@admin.register(Configuracion)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Sitio", {"fields": ["nombre_sitio", "lema", "correo_contacto"]}),
        ("Cobros por Yape / Plin", {"fields": ["yape_numero", "plin_numero", "pago_titular", "yape_qr", "horario_activacion", "horas_activacion"]}),
        ("Atención", {"fields": ["whatsapp_soporte"]}),
    ]

    def has_add_permission(self, request):
        return not Configuracion.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
