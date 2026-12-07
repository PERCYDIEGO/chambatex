from django.urls import path

from . import views

app_name = "avisos"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.nuevo, name="nuevo"),
    path("video/firmar/", views.firmar_video, name="firmar_video"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("pedido/<int:pk>/", views.pedido_detalle, name="pedido"),
    path("<int:pk>/pausar/", views.pausar, name="pausar"),
    path("<int:pk>/postulantes/", views.postulantes, name="postulantes"),
    path("planes/", views.planes, name="planes"),
    path("planes/<slug:codigo>/pagar/", views.pagar, name="pagar"),
    path("pago/<int:pk>/recibido/", views.pago_recibido, name="pago_recibido"),
]
