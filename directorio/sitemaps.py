from django.conf import settings
from django.contrib.sitemaps import Sitemap as _SitemapDjango
from django.db.models import Q
from django.urls import reverse

from .models import Perfil, Tipo


class Sitemap(_SitemapDjango):
    """Claude 01-12-2026: el mapa del sitio decía example.com (django.contrib.sites). En producción usa el dominio propio."""
    def get_domain(self, site=None):
        return settings.DOMINIO_CANONICO or super().get_domain(site)

    def get_protocol(self, protocol=None):
        return "https" if settings.DOMINIO_CANONICO else super().get_protocol(protocol)


class PerfilSitemap(Sitemap):
    """Cada ficha con contenido propio es una página que Google puede mostrar: «taller de polos en SJL».
    Las fichas importadas sin dueño, sin descripción y sin reseñas llevan noindex (ver ficha.html) y no van aquí."""
    changefreq = "weekly"
    limit = 5000

    def items(self):
        return (Perfil.objects.registrados()  # Percy 07-12-2026: el Directorio es solo de registrados
                .order_by("id"))

    def lastmod(self, obj):
        return obj.actualizado


class PaginasSitemap(Sitemap):
    changefreq = "daily"

    def items(self):
        from avisos.models import Aviso

        listados = [r for r, t in (("talleres", Tipo.TALLER), ("maquinistas", Tipo.MAQUINISTA), ("proveedores", Tipo.PROVEEDOR), ("tiendas", Tipo.TIENDA))
                    if Perfil.objects.registrados().filter(tipo=t).exists()]
        if Aviso.vigentes().filter(tipo=Aviso.Tipo.VENTA, categoria="maquina").exists():
            listados.append("maquinas-en-venta")
        return ["/"] + listados + ["guia:precios", "guia:guias", "guia:zonas", "avisos:lista", "comunidad:lista", "avisos:planes", "terminos", "cursos:lista"] + self._cursos()

    @staticmethod
    def _cursos():
        from sitio.models import Curso
        return list(Curso.objects.filter(activo=True))

    def location(self, item):
        if hasattr(item, "get_absolute_url"):  # cada curso tiene su página
            return item.get_absolute_url()
        if item == "/":
            return "/"
        if item == "terminos":
            return reverse("terminos")
        if item == "maquinas-en-venta":
            return reverse("avisos:lista") + "?tipo=venta&categoria=maquina"
        if ":" in item:
            return reverse(item)
        return reverse("directorio:explorar", args=[item])
