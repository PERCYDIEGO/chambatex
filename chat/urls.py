from django.urls import path
from . import grupo, views

app_name = "chat"
urlpatterns = [
    path("", views.bandeja, name="bandeja"),
    path("grupo/", grupo.sala, name="grupo"),
    path("grupo/enviar/", grupo.enviar, name="grupo_enviar"),
    path("grupo/campana/", grupo.campana, name="grupo_campana"),
    path("grupo/borrar/<int:mensaje_id>/", grupo.borrar, name="grupo_borrar"),
    path("grupo/reportar/<int:mensaje_id>/", grupo.reportar, name="grupo_reportar"),
    path("grupo/invitacion/<str:token>/", grupo.invitacion, name="grupo_invitacion"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/enviar/", views.enviar, name="enviar"),
    path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
    path("<int:pk>/proponer/", views.proponer, name="proponer"),
    path("<int:pk>/whatsapp/compartir/", views.compartir_whatsapp, name="compartir_whatsapp"),
    path("<int:pk>/whatsapp/", views.abrir_whatsapp, name="abrir_whatsapp"),
    path("propuesta/<int:propuesta_id>/responder/", views.responder, name="responder"),
    path("tratos/", views.tratos, name="tratos"),
    path("iniciar/aviso/<int:aviso_id>/", views.iniciar_aviso, name="iniciar_aviso"),
    path("iniciar/perfil/<int:perfil_id>/", views.iniciar_perfil, name="iniciar_perfil"),
    path("reportar/<int:mensaje_id>/", views.reportar, name="reportar"),
    path("bloquear/<int:usuario_id>/", views.bloquear, name="bloquear"),
    path("adjunto/<int:mensaje_id>/", views.adjunto, name="adjunto"),
    path("realtime/token/", views.realtime_token, name="realtime_token"),
]

