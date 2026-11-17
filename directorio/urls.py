from django.urls import path, re_path

from . import contacto, views

app_name = "directorio"
TIPOS = "talleres|maquinistas|proveedores|tiendas|sastres|rectas|rematches"
urlpatterns = [
    path("mi-ficha/", views.mi_ficha, name="mi_ficha"),
    path("contactar/ficha/<int:pk>/", contacto.perfil, name="contactar_perfil"),
    path("contactar/aviso/<int:pk>/", contacto.aviso, name="contactar_aviso"),
    path("mi-ficha/foto/<int:pk>/borrar/", views.borrar_foto, name="borrar_foto"),
    re_path(rf"^(?P<ruta>{TIPOS})/$", views.explorar, name="explorar"),
    re_path(rf"^(?P<ruta>{TIPOS})/(?P<slug>[-\w]+)/$", views.ficha, name="ficha"),
    re_path(rf"^(?P<ruta>{TIPOS})/(?P<slug>[-\w]+)/reclamar/$", views.reclamar, name="reclamar"),
]
