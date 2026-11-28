from django.urls import path

from . import views

app_name = "cuentas"
urlpatterns = [
    path("entrar/", views.entrar, name="entrar"),
    path("crear-cuenta/", views.registro, name="registro"),
    path("clave/", views.clave, name="clave"),
    path("nombre/", views.nombre, name="nombre"),
    path("beneficios/", views.beneficios, name="beneficios"),
    path("verificar-celular/", views.verificar_celular, name="verificar_celular"),
    path("crear-clave/", views.crear_clave_antigua, name="crear_clave_antigua"),
    path("olvide-mi-clave/", views.olvide, name="olvide"),
    path("bienvenida/", views.bienvenida, name="bienvenida"),
    path("empecemos/", views.empecemos, name="empecemos"),
    path("salir/", views.salir, name="salir"),
    path("eliminar/", views.eliminar, name="eliminar"),
]
