"""Rutas de «Continuar con Google / Facebook» (django-allauth).

NO usamos include("allauth.urls"): publicaría /cuenta/login/, /cuenta/password/reset/… y el equipo podría entrar
con su clave por ahí, sin el freno del panel. Solo publicamos el ida y vuelta con cada proveedor y el paso
«Falta un paso». Los nombres account_* que allauth necesita llevan a nuestra página de entrar.
"""
from allauth.socialaccount import views as social_views
from allauth.socialaccount.providers.facebook.provider import FacebookProvider
from allauth.socialaccount.providers.google.provider import GoogleProvider
from allauth.socialaccount.providers.oauth2.urls import default_urlpatterns
from django.urls import path
from django.views.generic.base import RedirectView

_entrar = RedirectView.as_view(pattern_name="cuentas:entrar", query_string=True)

urlpatterns = [
    *default_urlpatterns(GoogleProvider),
    *default_urlpatterns(FacebookProvider),
    path("social/cancelado/", social_views.login_cancelled, name="socialaccount_login_cancelled"),
    path("social/error/", social_views.login_error, name="socialaccount_login_error"),
    path("social/registro/", social_views.signup, name="socialaccount_signup"),
    # allauth los nombra al salir de un flujo; todos llevan a nuestra página de entrar
    path("social/entrar/", _entrar, name="account_login"),
    path("social/alta/", _entrar, name="account_signup"),
    path("social/inactiva/", _entrar, name="account_inactive"),
]
