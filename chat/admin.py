from django.contrib import admin
from .models import Bloqueo, Conversacion, Mensaje, Participante, Reporte


@admin.register(Conversacion)
class ConversacionAdmin(admin.ModelAdmin):
    list_display = ("id", "tipo", "titulo", "aviso", "perfil", "activa", "actualizado")
    list_filter = ("tipo", "activa")
    search_fields = ("titulo", "aviso__titulo", "perfil__nombre")


@admin.register(Mensaje)
class MensajeAdmin(admin.ModelAdmin):
    list_display = ("id", "conversacion", "autor", "creado", "oculto", "tiene_adjunto")
    list_filter = ("oculto", "creado")
    search_fields = ("texto", "autor__nombre", "autor__celular")


@admin.register(Reporte)
class ReporteAdmin(admin.ModelAdmin):
    list_display = ("id", "reportante", "usuario_reportado", "mensaje", "estado", "creado")
    list_filter = ("estado",)


admin.site.register(Participante)
admin.site.register(Bloqueo)
