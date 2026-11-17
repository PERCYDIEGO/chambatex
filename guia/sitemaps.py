from django.contrib.sitemaps import Sitemap

from .models import Articulo


class ArticuloSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return Articulo.objects.filter(publicado=True).exclude(origen="demo").order_by("id")

    def lastmod(self, obj):
        return obj.actualizado
