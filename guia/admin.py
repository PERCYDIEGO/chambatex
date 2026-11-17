from django.contrib import admin

from .models import Articulo, PrecioReferencia


@admin.register(PrecioReferencia)
class PrecioAdmin(admin.ModelAdmin):
    list_display = ("concepto", "categoria", "unidad", "desde", "hasta", "condicion", "actualizado", "origen", "activo")
    list_filter = ("categoria", "activo", "origen")
    list_editable = ("desde", "hasta", "activo")
    search_fields = ("concepto", "nota")
    autocomplete_fields = ()


@admin.register(Articulo)
class ArticuloAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "fecha_evento", "destacado", "publicado", "origen")
    list_filter = ("categoria", "publicado", "destacado", "origen")
    list_editable = ("destacado", "publicado")
    search_fields = ("titulo", "resumen", "cuerpo")
    prepopulated_fields = {"slug": ("titulo",)}
