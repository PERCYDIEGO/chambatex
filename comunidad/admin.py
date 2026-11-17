from django.contrib import admin

from .models import Post, Respuesta


class RespuestaInline(admin.TabularInline):
    model = Respuesta
    extra = 0
    raw_id_fields = ["autor"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["titulo", "tipo", "autor", "votos", "num_respuestas", "estado", "creado"]
    list_filter = ["tipo", "estado"]
    search_fields = ["titulo", "cuerpo", "autor__nombre", "autor__celular"]
    raw_id_fields = ["autor"]
    inlines = [RespuestaInline]
    actions = ["ocultar"]

    @admin.action(description="Ocultar por moderación")
    def ocultar(self, request, qs):
        qs.update(estado=Post.Estado.OCULTO)
