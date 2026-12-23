from django.urls import path

from . import views_cursos

app_name = "cursos"
urlpatterns = [
    path("", views_cursos.lista, name="lista"),
    path("<slug:slug>/muestra/", views_cursos.muestra, name="muestra"),
    path("<slug:slug>/", views_cursos.detalle, name="detalle"),
]
