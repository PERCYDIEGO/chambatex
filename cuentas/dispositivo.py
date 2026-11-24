"""Recuerda en qué navegador se usó cada cuenta (council 22-11-2026).

Mientras el código de ingreso se muestra en pantalla (sin SMS), cualquiera que escriba un celular ve su código.
Para que nadie entre a la cuenta de otro, una cuenta que ya existe solo puede volver a entrar con ese código desde
un navegador donde ya tuvo sesión. Lo guardamos en una cookie firmada (no se puede falsificar) con los id de cuenta.
Las cuentas del equipo (staff/superusuario) nunca entran con código en pantalla: usan el panel con contraseña.
"""
from django.conf import settings

COOKIE = "ct_disp"
SALT = "chambatex.dispositivo"
MAX_CUENTAS = 5
DURACION = 60 * 60 * 24 * 400  # ~13 meses


def cuentas_recordadas(request) -> list[int]:
    try:
        valor = request.get_signed_cookie(COOKIE, default="", salt=SALT, max_age=DURACION)
    except Exception:  # cookie alterada o vencida: como si no existiera
        return []
    return [int(x) for x in valor.split(",") if x.isdigit()]


def recordar(request, response, usuario) -> None:
    if usuario.is_staff or usuario.is_superuser:
        return
    ids = [i for i in cuentas_recordadas(request) if i != usuario.pk]
    ids = [usuario.pk, *ids][:MAX_CUENTAS]
    response.set_signed_cookie(COOKIE, ",".join(map(str, ids)), salt=SALT, max_age=DURACION, httponly=True,
                               secure=settings.SESSION_COOKIE_SECURE, samesite="Lax")


def puede_entrar_con_codigo(request, usuario) -> bool:
    """¿Se puede abrir esta cuenta con el código que se ve en pantalla? Con SMS real no hay restricción."""
    if not settings.OTP_MOSTRAR_EN_PANTALLA or usuario is None:
        return True
    if usuario.is_staff or usuario.is_superuser:
        return False
    return usuario.pk in cuentas_recordadas(request)


class ObligarCambioClave:
    """Quien entró con una contraseña temporal del equipo no usa la web hasta crear la suya (council 24-11)."""
    LIBRES = ("/cuenta/clave/", "/cuenta/salir/", "/static/", "/media/", "/salud/", "/privacidad/", "/terminos/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if (usuario is not None and usuario.is_authenticated and getattr(usuario, "debe_cambiar_clave", False)
                and not request.path.startswith(self.LIBRES)):
            from django.shortcuts import redirect
            from django.utils.http import urlencode
            return redirect("/cuenta/clave/?" + urlencode({"next": request.get_full_path()}))
        return self.get_response(request)


class RecordarDispositivo:
    """Quien ya tiene sesión abierta (p. ej. desde antes de este cambio) queda recordado en su navegador."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated and usuario.pk not in cuentas_recordadas(request):
            recordar(request, response, usuario)
        return response
