from django.contrib import admin

from .models import Configuracion, SolicitudDatos


@admin.register(Configuracion)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Sitio", {"fields": ["nombre_sitio", "lema", "descripcion", "correo_contacto"]}),
        ("Cobros por Yape / Plin", {"fields": ["yape_numero", "plin_numero", "pago_titular", "yape_qr", "horario_activacion", "horas_activacion", "dias_prueba"]}),
        ("Atención", {"fields": ["whatsapp_soporte", "whatsapp_alertas"]}),
        ("Responsable legal", {"fields": ["responsable_nombre", "responsable_ruc", "responsable_domicilio", "responsable_correo"]}),
    ]

    def has_add_permission(self, request):
        return not Configuracion.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SolicitudDatos)
class SolicitudDatosAdmin(admin.ModelAdmin):
    list_display = ["id", "tipo", "nombre", "creado", "atendido"]
    list_filter = ["tipo", "atendido"]
    search_fields = ["nombre", "detalle", "correo", "celular"]
    readonly_fields = ["creado"]
