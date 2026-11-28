import secrets

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.core.cache import cache

from sitio.models import SolicitudDatos

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    ordering = ["-creado"]
    list_display = ["nombre", "celular", "rol", "celular_verificado", "debe_cambiar_clave", "is_active", "creado"]
    actions = ["clave_temporal", "marcar_verificado"]
    list_filter = ["rol", "celular_verificado", "is_active", "is_staff"]
    search_fields = ["nombre", "celular"]
    fieldsets = [
        (None, {"fields": ["celular", "nombre", "rol", "celular_verificado", "password", "debe_cambiar_clave"]}),
        ("Permisos", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Fechas", {"fields": ["creado", "last_login"]}),
    ]
    add_fieldsets = [(None, {"fields": ["celular", "nombre", "rol", "password1", "password2"]})]

    @admin.action(description="Dar contraseña temporal (olvidó su contraseña)")
    def clave_temporal(self, request, queryset):
        """Paso 1: pide los 4 últimos dígitos del número que escribió por WhatsApp (deben ser los de la cuenta).
        Paso 2: muestra la contraseña temporal UNA vez, en la página (no en un mensaje). Vence en 24 horas y,
        al entrar con ella, la persona no puede usar la web hasta crear la suya (council 24-11)."""
        from datetime import timedelta
        from django.template.response import TemplateResponse
        from django.utils import timezone
        if queryset.count() != 1:
            self.message_user(request, "Elige una sola cuenta.", messages.ERROR)
            return None
        u = queryset.first()
        if u.is_staff or u.is_superuser:
            self.message_user(request, "Las cuentas del equipo cambian su contraseña desde su perfil.", messages.ERROR)
            return None
        ctx = {**self.admin_site.each_context(request), "opts": self.model._meta, "usuario": u,
               "title": "Contraseña temporal", "accion": "clave_temporal"}
        digitos = (request.POST.get("ultimos4") or "").strip()
        if request.POST.get("confirmar"):
            if digitos != u.celular[-4:]:
                ctx["error"] = "Esos 4 dígitos no son los de esta cuenta. Si te escribió desde otro número, no es el dueño."
            elif request.POST.get("confirmo") is not None and request.POST.get("confirmo") != "1":
                ctx["error"] = "Confirma que quien te escribió por WhatsApp usa el celular de esta cuenta."
            else:
                clave_cache = f"clave-temp:{u.pk}:{request.user.pk}"
                if cache.get(clave_cache):
                    ctx["error"] = "Ya generaste una clave para esta cuenta en los últimos minutos. Espera antes de generar otra."
                else:
                    alfabeto = "abcdefghjkmnpqrstuvwxyz23456789"  # sin 0/o ni 1/l, para dictarla sin confusión
                    ctx["temporal"] = "".join(secrets.choice(alfabeto) for _ in range(8))
                    u.set_password(ctx["temporal"])
                    u.debe_cambiar_clave = True
                    u.clave_temporal_hasta = timezone.now() + timedelta(hours=24)
                    u.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_hasta"])
                    cache.set(clave_cache, 1, 600)
                    SolicitudDatos.objects.filter(
                        detalle__contains=f"Recuperar contraseña de mi cuenta: {u.celular}", atendido=False
                    ).update(atendido=True, respuesta=f"Clave temporal entregada por {request.user.nombre} "
                                                        f"el {timezone.now():%d/%m/%Y %H:%M}; confirmado por WhatsApp.")
        respuesta = TemplateResponse(request, "admin/cuentas/clave_temporal.html", ctx)
        respuesta["Cache-Control"] = "no-store"
        respuesta["Pragma"] = "no-cache"
        return respuesta

    @admin.action(description="Marcar celular verificado (lo confirmé por WhatsApp)")
    def marcar_verificado(self, request, queryset):
        # Claude 27-11-2026: uno por uno con save() para que corra la señal post_save (avisos/signals.py): publica el
        # aviso en espera Y entrega la bienvenida y el premio del referido. Con update() no se entregaban las ofertas.
        n = 0
        for u in queryset.filter(is_staff=False, celular_verificado=False):
            u.celular_verificado = True
            u.save(update_fields=["celular_verificado"])
            n += 1
        self.message_user(request, f"{n} cuenta(s) con el celular verificado (avisos en espera publicados y ofertas entregadas).")
