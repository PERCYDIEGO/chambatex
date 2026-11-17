from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    ordering = ["-creado"]
    list_display = ["nombre", "celular", "rol", "celular_verificado", "is_active", "creado"]
    list_filter = ["rol", "celular_verificado", "is_active", "is_staff"]
    search_fields = ["nombre", "celular"]
    fieldsets = [
        (None, {"fields": ["celular", "nombre", "rol", "celular_verificado", "password"]}),
        ("Permisos", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Fechas", {"fields": ["creado", "last_login"]}),
    ]
    add_fieldsets = [(None, {"fields": ["celular", "nombre", "rol", "password1", "password2"]})]
