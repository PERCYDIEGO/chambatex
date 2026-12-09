from django.contrib import admin
from django.utils.html import format_html
from .models import (PrendaArmado, OperacionArmado, CostoOperacion, RecetaPrenda, RecetaOperacion,
                     ComentarioArmado, ReaccionArmado)


class RecetaOperacionInline(admin.TabularInline):
    model = RecetaOperacion
    extra = 0
    autocomplete_fields = ['operacion']
    ordering = ['orden']
    fields = ['operacion', 'veces', 'orden', 'precio', 'maquina', 'zona', 'es_opcional', 'notas']


class OperacionArmadoInline(admin.TabularInline):
    model = OperacionArmado
    extra = 0
    ordering = ['orden']
    fields = ['nombre', 'codigo', 'orden', 'grupo', 'icono', 'veces_default', 'unidad', 'servicio_ref', 'maquina_requerida', 'activa']
    autocomplete_fields = ['servicio_ref', 'maquina_requerida']


@admin.register(PrendaArmado)
class PrendaArmadoAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'prenda_catalogo', 'codigo', 'icono', 'orden', 'activa', 'total_ops', 'consenso_talleres', 'actualizada']
    list_filter = ['activa', 'prenda_catalogo__nombre']
    search_fields = ['codigo', 'nombre', 'prenda_catalogo__nombre', 'descripcion']
    ordering = ['orden', 'prenda_catalogo__nombre']
    inlines = [OperacionArmadoInline]
    readonly_fields = ['imagen_thumb'] if True else []

    fields = ['nombre', 'prenda_catalogo', 'codigo', 'silueta', 'icono', 'imagen', 'imagen_thumb', 'descripcion',
              'orden', 'activa', 'creada', 'actualizada']

    def total_ops(self, obj):
        return obj.operaciones.filter(activa=True).count()
    total_ops.short_description = 'Ops activas'

    def imagen_thumb(self, obj):
        if obj.imagen:
            return format_html('<img src="{}" style="max-height: 100px; max-width: 100px;">', obj.imagen.url)
        return "(sin imagen)"
    imagen_thumb.short_description = "Vista previa"


@admin.register(OperacionArmado)
class OperacionArmadoAdmin(admin.ModelAdmin):
    list_display = ['prenda', 'orden', 'nombre', 'codigo', 'grupo', 'veces_default', 'unidad', 'servicio_ref', 'maquina_requerida', 'activa']
    list_filter = ['grupo', 'activa', 'prenda__prenda_catalogo']
    search_fields = ['nombre', 'codigo', 'descripcion']
    ordering = ['prenda', 'orden']
    autocomplete_fields = ['prenda', 'servicio_ref', 'maquina_requerida']


@admin.register(CostoOperacion)
class CostoOperacionAdmin(admin.ModelAdmin):
    list_display = ['operacion', 'valor', 'moneda', 'fuente', 'taller', 'usuario', 'actualizada']
    list_filter = ['fuente', 'moneda', 'taller', 'usuario']
    search_fields = ['operacion__nombre', 'notas']
    ordering = ['-actualizada']
    autocomplete_fields = ['operacion', 'taller', 'usuario']
    readonly_fields = ['actualizada']


@admin.register(RecetaPrenda)
class RecetaPrendaAdmin(admin.ModelAdmin):
    list_display = ['prenda', 'total_operaciones', 'costo_referencia_total', 'actualizada']
    search_fields = ['prenda__codigo', 'prenda__prenda_catalogo__nombre']
    inlines = [RecetaOperacionInline]

@admin.register(ComentarioArmado)
class ComentarioArmadoAdmin(admin.ModelAdmin):
    list_display = ['prenda', 'autor', 'texto_corto', 'estado', 'creado']
    list_filter = ['estado', 'prenda']
    list_editable = ['estado']
    search_fields = ['texto', 'autor__nombre']
    raw_id_fields = ['autor']

    def texto_corto(self, obj):
        return obj.texto[:80]
    texto_corto.short_description = 'Comentario'


@admin.register(ReaccionArmado)
class ReaccionArmadoAdmin(admin.ModelAdmin):
    list_display = ['prenda', 'usuario', 'tipo', 'precio_propio', 'creado']
    list_filter = ['tipo', 'prenda']
    raw_id_fields = ['usuario']


def _consenso_talleres(self, obj):
    """Percy 09-12-2026: el voto de talleres SUGIERE mover el rango; el admin decide (nunca se aplica solo)."""
    from .consenso import consenso
    obj.costo_total = float(getattr(getattr(obj, 'receta', None), 'costo_referencia_total', 0) or 0)
    d = consenso([obj])[obj.id]
    c = d['cose']
    if not c['total']:
        return '—'
    txt = f"{c['justo']}/{c['bajo']}/{c['alto']} (justo/bajo/alto)"
    if d['sugerencia']:
        txt += f" → sugerencia: {d['sugerencia']}"
    if d['rango_fuente'] != 'estimado':
        txt += f" · {d['rango_fuente']}: S/ {d['rango'][0]:,.2f} – {d['rango'][1]:,.2f}"
    return txt
_consenso_talleres.short_description = 'Votos de talleres'
PrendaArmadoAdmin.consenso_talleres = _consenso_talleres

