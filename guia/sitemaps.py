from directorio.sitemaps import Sitemap  # Claude 01-12-2026: con el dominio propio

from .models import Articulo


class ArticuloSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return Articulo.objects.filter(publicado=True).exclude(origen="demo").order_by("id")

    def lastmod(self, obj):
        return obj.actualizado
