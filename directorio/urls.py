from django.urls import path, re_path
from django.views.generic import RedirectView

from . import contacto, views

app_name = "directorio"
TIPOS = "talleres|maquinistas|proveedores|tiendas"
urlpatterns = [
    path("mi-ficha/", views.mi_ficha, name="mi_ficha"),
    path("ficha/nueva/", RedirectView.as_view(url="/mi-ficha/", permanent=False)),
    path("mi-ficha/verificar/", views.verificar, name="verificar"),
    path("mi-ficha/verificar/<int:pk>/quitar/", views.verificar_quitar, name="verificar_quitar"),
    path("maquinas/", views.maquinas, name="maquinas"),
    path("maquinas/ver/<slug:slug>/", views.maquina_detalle, name="maquina_detalle"),
    path("insumos/", views.insumos, name="insumos"),
    path("contactar/ficha/<int:pk>/", contacto.perfil, name="contactar_perfil"),
    path("contactar/aviso/<int:pk>/", contacto.aviso, name="contactar_aviso"),
    path("contactar/facebook/<int:pk>/", contacto.facebook, name="contactar_facebook"),
    path("contactar/pedido-messenger/<int:pk>/", contacto.pedido_messenger, name="pedido_messenger"),
    path("contactar/pedido/<int:pk>/", contacto.pedido, name="contactar_pedido"),
    path("contactar/pedido/<int:pk>/publicacion/", contacto.pedido_publicacion, name="pedido_publicacion"),
    path("contactar/pedido/<int:pk>/invitar/", contacto.pedido_invitar, name="pedido_invitar"),
    path("mi-ficha/foto/<int:pk>/borrar/", views.borrar_foto, name="borrar_foto"),
    # rutas de tipos que se quitaron el 17-11-2026: ahora son maquinistas con especialidad
    re_path(r"^(sastres|muestristas)/", RedirectView.as_view(url="/maquinistas/?especialidad=muestrista", permanent=True)),
    re_path(r"^rectas/", RedirectView.as_view(url="/maquinistas/?especialidad=rectista", permanent=True)),
    re_path(r"^(rematches|remalles)/", RedirectView.as_view(url="/maquinistas/?especialidad=remalladora", permanent=True)),
    re_path(rf"^(?P<ruta>{TIPOS})/$", views.explorar, name="explorar"),
    re_path(rf"^(?P<ruta>{TIPOS})/(?P<slug>[-\w]+)/$", views.ficha, name="ficha"),
    re_path(rf"^(?P<ruta>{TIPOS})/(?P<slug>[-\w]+)/reclamar/$", views.reclamar, name="reclamar"),
]
