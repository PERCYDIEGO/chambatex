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
    fields = ["tipo", "marca", "estado", "cantidad", "serie", "serie_repetida"]
    readonly_fields = ["serie_repetida"]  # Percy 07-12-2026: la serie completa solo la ve el equipo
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


# ---------- Verificación (Percy 03-12-2026) ----------
from django.utils.html import format_html  # noqa: E402

from . import verificacion as verif_srv  # noqa: E402
from .models import DocumentoVerificacion, Verificacion  # noqa: E402


class DocumentoInline(admin.TabularInline):
    model = DocumentoVerificacion
    extra = 0
    fields = ["tipo", "ver", "nombre", "creado"]
    readonly_fields = ["tipo", "ver", "nombre", "creado"]
    can_delete = True

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="archivo")
    def ver(self, obj):
        if not obj.archivo:
            return "—"
        url = obj.archivo.url
        if obj.archivo.name.endswith(".pdf"):
            return format_html('<a href="{}" target="_blank" rel="noopener">Abrir PDF</a>', url)
        return format_html('<a href="{0}" target="_blank" rel="noopener"><img src="{0}" alt="" style="max-height:160px;max-width:220px;border-radius:8px"></a>', url)


@admin.register(Verificacion)
class VerificacionAdmin(admin.ModelAdmin):
    """Revisa los documentos: el recibo y el local deben coincidir con la zona de la ficha; las fotos, ser del local."""
    list_display = ["quien", "tipo_ficha", "estado", "num_maquinas", "num_personas", "sellos", "enviada", "vence"]
    list_filter = ["estado", "perfil__tipo", "usuario__rol"]
    list_select_related = ["perfil", "usuario"]
    search_fields = ["perfil__nombre", "usuario__nombre"]
    raw_id_fields = ["perfil"]
    readonly_fields = ["perfil", "usuario", "series_repetidas", "enviada", "revisada", "revisada_por", "vence", "creado", "falta",
                       "capacidad_total", "capacidad_detalle", "sellos"]
    fields = ["perfil", "usuario", "estado", "nota", "series_repetidas", "num_maquinas", "num_personas", "permiso_fotos", "video_url",
              "capacidad_total", "capacidad_detalle", "sellos", "falta",
              "enviada", "revisada", "revisada_por", "vence", "creado"]
    inlines = [DocumentoInline]
    actions = ["aprobar", "rechazar"]
    ordering = ["-enviada"]

    @admin.display(description="ficha o cuenta")
    def quien(self, obj):
        return obj.nombre  # sin el celular (Ley 29733)

    @admin.display(description="tipo")
    def tipo_ficha(self, obj):
        return obj.tipo_display

    @admin.display(description="series repetidas en otra ficha")
    def series_repetidas(self, obj):
        if not obj.perfil_id:
            return "—"
        filas = []
        for m in obj.perfil.maquinas.filter(serie_repetida=True).select_related("tipo"):
            otras = ", ".join(str(o.perfil) for o in m.otras_con_misma_serie().select_related("perfil")[:3])
            filas.append(f"{m.tipo.nombre} ({m.serie}) también en: {otras}")
        return "; ".join(filas) or "Ninguna"

    @admin.display(description="lo que falta")
    def falta(self, obj):
        return "; ".join(verif_srv.faltan(obj)) or "Nada: está completa"

    @admin.display(description="sellos")
    def sellos(self, obj):
        if not obj.vigente:
            return "—"
        return " · ".join(("✓ " if s["logrado"] else "✗ ") + s["titulo"] for s in obj.sellos)

    def save_model(self, request, obj, form, change):
        cambio = "estado" in form.changed_data
        super().save_model(request, obj, form, change)
        if cambio and obj.estado == Verificacion.Estado.APROBADA:
            verif_srv.aprobar(obj, request.user)
        elif cambio and obj.estado == Verificacion.Estado.RECHAZADA:
            verif_srv.rechazar(obj, obj.nota, request.user)

    @admin.action(description="Aprobar: dar el sello «Verificado» por 1 año")
    def aprobar(self, request, qs):
        for v in qs:
            verif_srv.aprobar(v, request.user)
        self.message_user(request, f"{qs.count()} verificación(es) aprobada(s).")

    @admin.action(description="Rechazar (escribe antes en «qué falta corregir»)")
    def rechazar(self, request, qs):
        for v in qs:
            verif_srv.rechazar(v, v.nota, request.user)
        self.message_user(request, f"{qs.count()} verificación(es) rechazada(s).")
