from django.urls import path
from . import views, realtime

app_name = "chat"
urlpatterns = [
    path("", views.bandeja, name="bandeja"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/enviar/", views.enviar, name="enviar"),
    path("iniciar/aviso/<int:aviso_id>/", views.iniciar_aviso, name="iniciar_aviso"),
    path("iniciar/perfil/<int:perfil_id>/", views.iniciar_perfil, name="iniciar_perfil"),
    path("reportar/<int:mensaje_id>/", views.reportar, name="reportar"),
    path("bloquear/<int:usuario_id>/", views.bloquear, name="bloquear"),
    path("adjunto/<int:mensaje_id>/", views.adjunto, name="adjunto"),
    path("realtime/token/", realtime.realtime_token, name="realtime_token"),
]

