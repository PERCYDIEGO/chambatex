from django.urls import path

from . import views

app_name = "cuentas"
urlpatterns = [
    path("entrar/", views.entrar, name="entrar"),
    path("codigo/", views.codigo, name="codigo"),
    path("codigo/reenviar/", views.reenviar, name="reenviar"),
    path("bienvenida/", views.bienvenida, name="bienvenida"),
    path("salir/", views.salir, name="salir"),
    path("eliminar/", views.eliminar, name="eliminar"),
]
