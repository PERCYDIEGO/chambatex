"""URLs para la sección /cursos/ de ChambaTex."""

from django.urls import path
from .views_cursos import listar_cursos

app_name = "cursos"

urlpatterns = [
    path("", listar_cursos, name="listar"),
]