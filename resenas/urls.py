from django.urls import path, re_path

from . import views

app_name = "resenas"
urlpatterns = [
    re_path(r"^(?P<ruta>talleres|maquinistas|proveedores|tiendas)/(?P<slug>[-\w]+)/resena/$", views.escribir, name="escribir"),
    path("resenas/<int:pk>/deshacer/", views.deshacer, name="deshacer"),
    path("resenas/<int:pk>/responder/", views.responder, name="responder"),
    path("resenas/<int:pk>/reportar/", views.reportar, name="reportar"),
]
