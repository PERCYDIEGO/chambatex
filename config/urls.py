from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.templatetags.static import static
from django.urls import include, path
from django.views.generic import RedirectView

from directorio.sitemaps import PaginasSitemap, PerfilSitemap
from guia.sitemaps import ArticuloSitemap
from guia import views as guia_views
from sitio import admin_actualizar, admin_vistas, vistas_novedades, views as sitio_views

admin.site.site_header = "ChambaTex — administración"
admin.site.site_title = "ChambaTex"
admin.site.index_title = "Centro de operación"

urlpatterns = [
    path(f"{settings.ADMIN_RUTA}/actualizar-leads/", admin.site.admin_view(admin_actualizar.actualizar), name="sitio_actualizar"),
    path(f"{settings.ADMIN_RUTA}/actualizar-leads/progreso/", admin.site.admin_view(admin_actualizar.progreso), name="sitio_actualizar_progreso"),
    path(f"{settings.ADMIN_RUTA}/recuperaciones/", admin.site.admin_view(admin_vistas.recuperaciones), name="sitio_recuperaciones"),
    path(f"{settings.ADMIN_RUTA}/invitar-talleres/", admin.site.admin_view(vistas_novedades.invitar_talleres), name="sitio_invitar_talleres"),
    path(f"{settings.ADMIN_RUTA}/invitar-talleres/<int:pk>/", admin.site.admin_view(vistas_novedades.invitar_taller), name="sitio_invitar_taller"),
    path(f"{settings.ADMIN_RUTA}/", admin.site.urls),
    path("", guia_views.inicio, name="inicio"),
    path("", include("guia.urls")),
    path("", include("directorio.urls")),
    path("", include("resenas.urls")),
    path("", include("opiniones.urls")),
    path("cuenta/", include("cuentas.urls")),
    path("cuenta/", include("cuentas.urls_social")),
    path("avisos/", include("avisos.urls")),
    path("comunidad/", include("comunidad.urls")),
    path("chat/", include("chat.urls")),
    path("armado/", include("armado.urls")),
    path("cursos/", include("sitio.urls_cursos")),
    path("para-ti/", vistas_novedades.para_ti, name="para_ti"),
    path("para-ti/lo-mio/", vistas_novedades.guardar_lo_mio, name="para_ti_lo_mio"),
    path("para-ti/chambatex.vcf", vistas_novedades.contacto_alertas, name="contacto_alertas"),
    path("avisos-celular/activar/", vistas_novedades.push_suscribir, name="push_suscribir"),
    path("avisos-celular/quitar/", vistas_novedades.push_quitar, name="push_quitar"),
    path("avisos-whatsapp/", vistas_novedades.avisos_whatsapp, name="avisos_whatsapp"),
    path("sw.js", vistas_novedades.service_worker, name="service_worker"),
    path("privacidad/", sitio_views.privacidad, name="privacidad"),
    path("w/<slug:video>/", sitio_views.ir_video, {"red": "whatsapp"}, name="ir_video_wa"),
    path("f/<slug:video>/", sitio_views.ir_video, {"red": "facebook"}, name="ir_video_fb"),
    path("terminos/", sitio_views.terminos, name="terminos"),
    path("datos/", sitio_views.datos, name="datos"),
    path("privado/<path:ruta>", sitio_views.privado, name="privado"),
    path("robots.txt", sitio_views.robots),
    path("salud/avisos/", sitio_views.salud_avisos, name="salud_avisos"),
    path("favicon.ico", RedirectView.as_view(url=static("favicon.ico"), permanent=True)),
    path("salud/", sitio_views.salud),
    path("dev-tg/<str:token>/", sitio_views.acceso_dev_telegram, name="acceso_dev_telegram"),
    path("avatar/previa/", sitio_views.avatar_previa, name="avatar_previa"),
    path("sitemap.xml", sitemap, {"sitemaps": {"perfiles": PerfilSitemap, "paginas": PaginasSitemap, "guias": ArticuloSitemap}},
         name="django.contrib.sitemaps.views.sitemap"),
]
if settings.SERVIR_MEDIA:
    from django.urls import re_path
    from django.views.static import serve
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]
