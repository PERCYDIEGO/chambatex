from django.contrib import admin
from django.db.models import Count

from .models import Configuracion, Curso, InteresCurso, SolicitudDatos


@admin.register(Configuracion)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Sitio", {"fields": ["nombre_sitio", "lema", "descripcion", "correo_contacto"]}),
        ("Cobros por Yape / Plin", {"fields": ["yape_numero", "plin_numero", "pago_titular", "yape_qr", "horario_activacion", "horas_activacion", "dias_prueba"]}),
        ("Atención", {"fields": ["whatsapp_soporte", "whatsapp_alertas"]}),
        ("Redes sociales", {"fields": ["facebook_enlace", "tiktok_usuario", "tiktok_enlace", "tiktok_council", "tiktok_descripcion"]}),
        ("Responsable legal", {"fields": ["responsable_nombre", "responsable_ruc", "responsable_domicilio", "responsable_correo"]}),
    ]

    def has_add_permission(self, request):
        return not Configuracion.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SolicitudDatos)
class SolicitudDatosAdmin(admin.ModelAdmin):
    list_display = ["id", "tipo", "nombre", "creado", "atendido"]
    list_filter = ["tipo", "atendido"]
    search_fields = ["nombre", "detalle", "correo", "celular"]
    readonly_fields = ["creado"]


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "presencial", "inicio", "lugar", "precio", "interesados_n", "orden", "activo"]
    list_filter = ["presencial"]
    fieldsets = [
        (None, {"fields": ["nombre", "slug", "gancho", "nivel", "icono", "orden", "activo"]}),
        ("Clase presencial", {"fields": ["presencial", "duracion_min", "inicio", "lugar", "precio", "cupos", "docente", "requisito", "sin_requisito"],
                              "description": "Lo que dejes vacío sale en la web como «por definir». Antes de poner fecha, mira qué "
                                             "día y zona prefieren en «Interesados en cursos»."}),
        ("Contenido", {"fields": ["dolores", "resultado", "preguntas", "aprenderas", "necesitas", "temario", "proyecto"]}),
        ("Lección gratis (para enganchar)", {"fields": ["muestra_titulo", "muestra"]}),
    ]
    list_editable = ["orden", "activo"]
    prepopulated_fields = {"slug": ["nombre"]}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_interesados=Count("interesados"))

    @admin.display(description="piden aviso", ordering="n_interesados")
    def interesados_n(self, obj):
        return obj.n_interesados


@admin.register(InteresCurso)
class InteresCursoAdmin(admin.ModelAdmin):
    list_display = ["celular", "curso", "horario", "zona", "creado", "avisado"]
    list_filter = ["curso", "horario", "zona", ("avisado", admin.EmptyFieldListFilter)]
    search_fields = ["celular"]
    raw_id_fields = ["usuario"]
    list_select_related = ["curso", "zona"]
    readonly_fields = ["politica_version"]

    def changelist_view(self, request, extra_context=None):
        InteresCurso.limpiar()
        return super().changelist_view(request, extra_context)
