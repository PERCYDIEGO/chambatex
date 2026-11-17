from django.urls import path

from . import views

app_name = "guia"
urlpatterns = [
    path("buscar/", views.buscar, name="buscar"),
    path("precios/", views.precios, name="precios"),
    path("guias/", views.guias, name="guias"),
    path("guias/<slug:slug>/", views.articulo, name="articulo"),
    path("zonas/", views.zonas, name="zonas"),
]
