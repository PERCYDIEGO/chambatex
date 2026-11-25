from django.contrib import admin
from .models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta, Reporte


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


@admin.register(Propuesta)
class PropuestaAdmin(admin.ModelAdmin):
    list_display = ("id", "que", "autor", "total", "fecha_entrega", "estado", "creado")
    list_filter = ("estado",)
    search_fields = ("que", "autor__nombre")
    raw_id_fields = ("conversacion", "autor", "respondida_por")
