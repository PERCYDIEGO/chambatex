from django.contrib import admin
from django.utils.html import format_html

from .grupo import enlace_invitacion
from .models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta, Reporte


@admin.register(Conversacion)
class ConversacionAdmin(admin.ModelAdmin):
    list_display = ("id", "tipo", "titulo", "aviso", "perfil", "activa", "publico", "actualizado")
    list_filter = ("tipo", "activa", "publico")
    search_fields = ("titulo", "aviso__titulo", "perfil__nombre")
    readonly_fields = ("invitacion",)

    @admin.display(description="Invitación (30 días)")
    def invitacion(self, obj):
        if obj and obj.pk and obj.tipo == Conversacion.Tipo.GRUPO and obj.activa:
            url = enlace_invitacion(obj)
            return format_html('<a href="{}">{}</a>', url, url)
        return "—"


@admin.register(Mensaje)
class MensajeAdmin(admin.ModelAdmin):
    list_display = ("id", "conversacion", "autor", "creado", "oculto", "tiene_adjunto")
    list_filter = ("oculto", "creado")
    search_fields = ("texto", "autor__nombre", "autor__celular")
    actions = ("ocultar", "restaurar")

    @admin.action(description="Ocultar mensajes")
    def ocultar(self, request, queryset):
        queryset.update(oculto=True)

    @admin.action(description="Restaurar mensajes")
    def restaurar(self, request, queryset):
        queryset.update(oculto=False)


@admin.register(Reporte)
class ReporteAdmin(admin.ModelAdmin):
    list_display = ("id", "reportante", "usuario_reportado", "mensaje", "estado", "creado")
    list_filter = ("estado",)


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("id", "conversacion", "usuario", "faltas", "silenciado_hasta", "expulsado")
    list_filter = ("expulsado", "conversacion__tipo")


admin.site.register(Bloqueo)


@admin.register(Propuesta)
class PropuestaAdmin(admin.ModelAdmin):
    list_display = ("id", "que", "autor", "total", "fecha_entrega", "estado", "creado")
    list_filter = ("estado",)
    search_fields = ("que", "autor__nombre")
    raw_id_fields = ("conversacion", "autor", "respondida_por")
