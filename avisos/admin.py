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

    actions = ["ya_agregado", "ya_sacado", "pidio_baja"]

    @admin.display(description="Lista de WhatsApp")
    def lista_difusion(self, obj):
        from . import alertas
        if obj.plan.codigo != alertas.PLAN_ALERTA:
            return "—"
        s = alertas.personas().get(obj.usuario_id)
        if s is None or s.pk != obj.pk:
            return "Renovó: mira su plan más nuevo"
        hacer = {"agregar": f"AGREGAR a {s.oficio}", "cambiar": f"CAMBIAR de {s.lista} a {s.oficio}", "sacar": f"SACAR de {s.lista}",
                 "revisar": "REVISAR: pagó y no tiene oficio"}.get(s.tarea, f"En {s.lista}" if s.lista else "Fuera de las listas")
        return f"{hacer} · {obj.usuario.celular}"

    @staticmethod
    def _de_alerta(qs):
        from . import alertas
        ultimas = alertas.personas()
        return [ultimas[o.usuario_id] for o in qs.filter(plan__codigo=alertas.PLAN_ALERTA) if ultimas[o.usuario_id].pk == o.pk]

    @admin.action(description="Alerta: ya lo puse en la lista de su oficio")
    def ya_agregado(self, request, qs):
        n = sum(Suscripcion.objects.filter(pk=s.pk).update(lista=s.oficio) for s in self._de_alerta(qs) if s.sigue and s.oficio)
        self.message_user(request, f"{n} en su lista.", messages.SUCCESS)

    @admin.action(description="Alerta: ya lo saqué de la lista")
    def ya_sacado(self, request, qs):
        n = sum(Suscripcion.objects.filter(usuario_id=s.usuario_id, plan_id=s.plan_id).update(lista="") and 1
                for s in self._de_alerta(qs) if not s.sigue)
        self.message_user(request, f"{n} fuera de las listas.", messages.SUCCESS)

    @admin.action(description="Alerta: respondió BAJA")
    def pidio_baja(self, request, qs):
        n = sum(Suscripcion.objects.filter(pk=s.pk).update(baja=timezone.now()) for s in self._de_alerta(qs))
        self.message_user(request, f"{n} con BAJA. Sácalo de la lista de WhatsApp.", messages.WARNING)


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
