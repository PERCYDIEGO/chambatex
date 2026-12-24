"""URLs principales de ChambaTex."""
from django.contrib import admin
from django.urls import path, include
from sitio import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("sitio.urls_core")),
    path("accounts/", include("cuentas.urls")),
    path("avisos/", include("avisos.urls")),
    path("directorio/", include("directorio.urls")),
    path("guia/", include("guia.urls")),
    path("cursos/", include("sitio.urls_cursos", namespace="cursos")),
    path("chat/", include("chat.urls")),
    path("contacto/", include("sitio.contacto_urls")),
    path("summernote/", include("django_summernote.urls")),
    # Panel unificado de leads
    path("panel-leads/", views.panel_leads, name="panel_leads"),
    # API de leads
    path("api/leads/", views.leads_data, name="leads_data"),
    # API de estado
    path("api/pipeline/status/", views.pipeline_status, name="pipeline_status"),
]