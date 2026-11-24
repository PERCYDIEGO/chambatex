from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.shortcuts import redirect


class AdaptadorSocial(DefaultSocialAccountAdapter):
    """«Continuar con Google / Facebook».

    - Nunca se une una cuenta por tener el mismo correo (SOCIALACCOUNT_EMAIL_AUTHENTICATION=False): solo entra la
      cuenta que se creó con ESE Google/Facebook. Así no se reabre el robo de cuentas del 22-11.
    - Las cuentas del equipo (staff/superusuario) no entran por aquí: usan el panel con contraseña.
    """

    def _rechazar(self, request, texto):
        messages.error(request, texto)
        raise ImmediateHttpResponse(redirect("cuentas:entrar"))

    def pre_social_login(self, request, sociallogin):
        user = sociallogin.user
        if sociallogin.is_existing and (user.is_staff or user.is_superuser):
            self._rechazar(request, "Las cuentas del equipo entran por el panel con su contraseña.")
        if sociallogin.is_existing and not user.is_active:
            self._rechazar(request, "Esta cuenta está desactivada.")

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        nombre = data.get("name") or " ".join(
            parte for parte in (data.get("first_name"), data.get("last_name")) if parte
        )
        if nombre and not getattr(user, "nombre", ""):
            user.nombre = nombre[:80]
        return user

    def is_auto_signup_allowed(self, request, sociallogin):
        return False  # siempre pasa por «Falta un paso» (celular, rol, política)

    def is_open_for_signup(self, request, sociallogin=None):
        return True

    def on_authentication_error(self, request, provider, error=None, exception=None, extra_context=None):
        self._rechazar(request, f"No pudimos entrar con {provider.name}. Inténtalo otra vez o entra con tu celular.")
