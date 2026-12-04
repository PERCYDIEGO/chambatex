from django.contrib import admin

from .models import Opinion


@admin.register(Opinion)
class OpinionAdmin(admin.ModelAdmin):
    list_display = ["creado", "usuario", "rol", "respuesta", "comentario"]
    list_filter = ["respuesta", "rol"]
    search_fields = ["usuario__nombre", "comentario"]
    readonly_fields = ["usuario", "rol", "pregunta", "respuesta", "comentario", "creado"]
