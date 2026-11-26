from django.contrib import admin
from django.db.models import Count, Q

from . import servicios
from .models import Reporte, Resena


class ReporteInline(admin.TabularInline):
    model = Reporte
    extra = 0
    readonly_fields = ["usuario", "motivo", "detalle", "creado"]


@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    list_display = ["perfil", "autor", "promedio_txt", "con_trato", "propuesta", "estado", "reportes_abiertos", "creado"]
    list_filter = ["estado", "perfil__tipo", "con_trato"]
    search_fields = ["perfil__nombre", "autor__nombre", "autor__celular", "texto"]
    raw_id_fields = ["perfil", "autor", "propuesta"]
    inlines = [ReporteInline]
    actions = ["publicar", "ocultar"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(abiertos=Count("reportes", filter=Q(reportes__resuelto=False)))

    @admin.display(description="Promedio")
    def promedio_txt(self, obj):
        return f"{obj.promedio:.1f}"

    @admin.display(description="Reportes", ordering="abiertos")
    def reportes_abiertos(self, obj):
        return obj.abiertos

    @admin.action(description="Publicar (mantener)")
    def publicar(self, request, qs):
        servicios.moderar(qs, Resena.Estado.PUBLICADA)

    @admin.action(description="Ocultar por moderación")
    def ocultar(self, request, qs):
        servicios.moderar(qs, Resena.Estado.OCULTA)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        servicios.recalcular(obj.perfil_id)
