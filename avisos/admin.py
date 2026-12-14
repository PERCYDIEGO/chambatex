from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from . import servicios
from .models import Aviso, Pago, PedidoBloqueo, PedidoVisto, Plan, Suscripcion


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["nombre", "precio", "avisos", "dias", "dias_aviso", "dias_destacado", "con_estadisticas", "recomendado", "orden", "activo"]
    list_editable = ["precio", "orden", "activo"]
    prepopulated_fields = {"codigo": ["nombre"]}


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    """Aquí se validan los Yape/Plin: mira la captura y aprueba o rechaza."""
    list_display = ["usuario", "plan", "monto_txt", "metodo", "numero_operacion", "ver_captura", "estado", "creado"]
    list_filter = ["estado", "metodo", "plan"]
    ordering = ["-creado"]
    search_fields = ["usuario__celular", "usuario__nombre", "numero_operacion"]
    readonly_fields = ["usuario", "plan", "monto", "captura_grande", "suscripcion", "revisado_por", "revisado_en", "creado"]
    fields = ["usuario", "plan", "monto", "metodo", "numero_operacion", "captura_grande", "estado", "nota", "suscripcion", "revisado_por", "revisado_en", "creado"]
    actions = ["aprobar", "rechazar"]

    @admin.display(description="Monto")
    def monto_txt(self, obj):
        return f"S/ {obj.monto:,.2f}"

    @admin.display(description="Captura")
    def ver_captura(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">Abrir</a>', obj.captura.url) if obj.captura else "—"

    @admin.display(description="Captura")
    def captura_grande(self, obj):
        return format_html(
            '<img src="{}" alt="Captura del pago de {}" loading="lazy" style="max-width:360px;max-height:520px;object-fit:contain;border-radius:8px">',
            obj.captura.url, obj.usuario,
        ) if obj.captura else "—"

    @admin.action(description="Aprobar y activar el plan")
    def aprobar(self, request, qs):
        n = 0
        for pago in qs.filter(estado=Pago.Estado.PENDIENTE):
            servicios.aprobar_pago(pago, request.user)
            n += 1
        self.message_user(request, f"{n} plan(es) activado(s).", messages.SUCCESS)

    @admin.action(description="Rechazar (la captura no corresponde)")
    def rechazar(self, request, qs):
        n = 0
        for pago in qs.filter(estado=Pago.Estado.PENDIENTE):
            servicios.rechazar_pago(pago, request.user, "No encontramos el pago. Escríbenos por WhatsApp con el número de operación.")
            n += 1
        self.message_user(request, f"{n} comprobante(s) rechazado(s). El usuario verá la nota y podrá enviar otro.", messages.WARNING)

    def save_model(self, request, obj, form, change):
        if change and "estado" in form.changed_data and obj.estado == Pago.Estado.APROBADO:
            obj.estado = Pago.Estado.PENDIENTE
            super().save_model(request, obj, form, change)
            servicios.aprobar_pago(obj, request.user)
        else:
            super().save_model(request, obj, form, change)


@admin.register(Suscripcion)
class SuscripcionAdmin(admin.ModelAdmin):
    list_display = ["usuario", "plan", "lista_difusion", "es_prueba", "avisos_restantes", "vence", "creado"]
    list_filter = ["plan", "es_prueba"]
    search_fields = ["usuario__celular", "usuario__nombre"]
    raw_id_fields = ["usuario"]

    def lookup_allowed(self, lookup, value, request=None):  # enlace del resumen diario: ?plan__codigo=alerta-al-toque
        return lookup == "plan__codigo" or super().lookup_allowed(lookup, value, request)

    @admin.display(description="Lista de WhatsApp")
    def lista_difusion(self, obj):
        from .alertas import PLAN_ALERTA, lista_de
        if obj.plan.codigo != PLAN_ALERTA:
            return "—"
        vencido = not obj.vence or obj.vence <= timezone.now()
        return f"{lista_de(obj.usuario)} · {obj.usuario.celular}" + (" (vencido: sácalo)" if vencido else "")


@admin.register(Aviso)
class AvisoAdmin(admin.ModelAdmin):
    list_display = ["titulo", "tipo", "origen", "autor", "perfil", "zona", "estado", "creado", "vence"]
    list_filter = ["tipo", "origen", "estado", "zona"]
    search_fields = ["titulo", "detalle", "autor__celular", "autor__nombre"]
    raw_id_fields = ["autor", "perfil", "suscripcion"]
    actions = ["ocultar"]

    @admin.action(description="Ocultar por moderación")
    def ocultar(self, request, qs):
        qs.update(estado=Aviso.Estado.OCULTO)


@admin.register(PedidoVisto)
class PedidoVistoAdmin(admin.ModelAdmin):
    """Nadie crea pedidos a mano (council 25-11-2026). Lo único que se cambia es «quitado a pedido del cliente»
    (derecho de retiro). El WhatsApp no se muestra: para invitar está el botón de la lista de clientes."""
    list_display = ("prendas", "cantidad", "zona", "dia", "con_whatsapp", "talleres", "invitado", "oculto")
    list_filter = ("oculto", "zona")
    search_fields = ("enlace",)
    fields = ("prendas", "cantidad", "zona", "dia", "enlace", "invitado", "oculto")
    readonly_fields = ("prendas", "cantidad", "zona", "dia", "enlace", "invitado")

    @admin.display(description="día", ordering="publicado")
    def dia(self, obj):
        return f"{obj.publicado:%d/%m/%Y %H:%M}"

    @admin.display(description="WhatsApp", boolean=True)
    def con_whatsapp(self, obj):
        return obj.contactable

    @admin.display(description="talleres que escribieron")
    def talleres(self, obj):
        return obj.contactos.count()

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        """Al marcar «quitado», la persona queda bloqueada para siempre (por la huella de su número)."""
        if obj.oculto and obj.whatsapp:
            PedidoBloqueo.objects.get_or_create(huella=PedidoBloqueo.huella_de(obj.whatsapp))
            PedidoVisto.objects.filter(whatsapp=obj.whatsapp).update(oculto=True)
        super().save_model(request, obj, form, change)


@admin.register(PedidoBloqueo)
class PedidoBloqueoAdmin(admin.ModelAdmin):
    list_display = ("creado",)
    readonly_fields = ("huella", "creado")

    def has_add_permission(self, request):
        return False
