"""URLs del módulo Armado de Prendas - ChambaTex."""

from django.urls import path
from .views import ArmadoIndexView, ArmadoDetalleView, ArmadoCalculadoraView

app_name = 'armado'

urlpatterns = [
    path('', ArmadoIndexView.as_view(), name='index'),
    path('<slug:codigo>/', ArmadoDetalleView.as_view(), name='detalle'),
    path('<slug:codigo>/calculadora/', ArmadoCalculadoraView.as_view(), name='calculadora'),
]