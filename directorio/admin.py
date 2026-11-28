from django.contrib import admin, messages

from . import servicios
from .models import Especialidad, FotoPerfil, MaquinaPerfil, Perfil, Prenda, Reclamo, Servicio, TipoMaquina, Zona


@admin.register(Zona, Prenda, Especialidad, TipoMaquina)
class CatalogoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "orden", "activo"]
    list_editable = ["orden", "activo"]
    search_fields = ["nombre", "sinonimos"]
    prepopulated_fields = {"slug": ["nombre"]}


@admin.register(Servicio)
class ServicioAdmin(CatalogoAdmin):
    list_display = ["nombre", "icono", "orden", "activo"]


class MaquinaInline(admin.TabularInline):
    model = MaquinaPerfil
    fields = ["tipo", "marca", "estado", "cantidad"]
    extra = 0


class FotoInline(admin.TabularInline):
    model = FotoPerfil
    extra = 0


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo", "zona", "dueno", "verificado", "num_resenas", "num_verificadas", "promedio", "origen", "activo"]
    list_filter = ["tipo", "origen", "verificado", "activo", "zona"]
    search_fields = ["nombre", "slug", "dueno__celular", "dueno__nombre"]
    raw_id_fields = ["dueno"]
    readonly_fields = ["num_resenas", "num_verificadas", "promedio", "promedio_verificado", "promedios_dim", "puntaje_orden", "vistas", "celular_huella", "creado", "actualizado"]
    filter_horizontal = ["prendas", "servicios", "busca_personal", "otros_oficios"]
    inlines = [MaquinaInline, FotoInline]
    actions = ["ocultar", "mostrar"]

    @admin.action(description="Ocultar del directorio")
    def ocultar(self, request, qs):
        qs.update(activo=False, oculto_por="")  # lo oculta el equipo: la sincronización no lo vuelve a mostrar

    @admin.action(description="Volver a mostrar")
    def mostrar(self, request, qs):
        qs.update(activo=True, oculto_por="")


@admin.register(Reclamo)
class ReclamoAdmin(admin.ModelAdmin):
    list_display = ["perfil", "usuario", "estado", "automatico", "creado"]
    list_filter = ["estado", "automatico"]
    raw_id_fields = ["perfil", "usuario"]
    actions = ["aprobar", "rechazar"]

    @admin.action(description="Aprobar: la ficha pasa a esta persona")
    def aprobar(self, request, qs):
        for r in qs.filter(estado="pendiente").select_related("usuario"):
            try:
                servicios.aprobar(r)
            except ValueError as e:
                self.message_user(request, f"{r.perfil}: {e}", messages.WARNING)

    @admin.action(description="Rechazar")
    def rechazar(self, request, qs):
        qs.filter(estado="pendiente").update(estado="rechazado")
