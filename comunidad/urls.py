from django.urls import path

from . import views

app_name = "comunidad"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.nuevo, name="nuevo"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/votar/", views.votar, name="votar"),
]
