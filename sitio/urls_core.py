"""URLs núcleo de sitio (home, About, etc.)."""

from django.urls import path
from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("about/", views.sobre, name="sobre"),
    path("contacto/", views.contacto, name="contacto"),
    path("terminos/", views.terminos, name="terminos"),
    path("politica/", views.politica, name="politica"),
    path("precios/", views.precios, name="precios"),
    path("guias/", views.guias, name="guias"),
    path("zonas/", views.zonas, name="zonas"),
    path("cursos/", views.listar_cursos, name="listar_cursos"),
]