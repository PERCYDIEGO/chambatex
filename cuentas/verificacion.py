from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse


def celular_verificado(usuario) -> bool:
    return bool(getattr(usuario, "is_authenticated", False) and (usuario.celular_verificado or usuario.is_staff or usuario.is_superuser))


def pedir_verificacion(request, mensaje=None):
    messages.warning(request, mensaje or "Para hacer esto, primero confirma tu celular con el equipo de ChambaTex.")
    sig = request.get_full_path()
    return redirect(f"{reverse('cuentas:verificar_celular')}?next={sig}")
