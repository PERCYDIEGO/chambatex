"""Percy 28-11-2026: la máquina de Marketplace en ChambaTex no tenía «Ver publicación» (su único contacto)."""
from django.test import TestCase


class EnlaceMarketplaceTests(TestCase):
    def test_tienda_conserva_el_enlace_de_marketplace(self):
        from directorio.management.commands.importar_hipertex import enlaces_validos
        salida = enlaces_validos([{"url": "https://www.facebook.com/marketplace/item/1886722935833397/", "fecha": "2026-11-28"},
                                  {"url": "https://www.facebook.com/marketplace/lima/", "texto": "x"},
                                  {"url": "https://www.facebook.com/marketplace/item/123/?ref=search", "texto": "y"}])
        self.assertEqual(salida[0]["url"], "https://www.facebook.com/marketplace/item/1886722935833397/")
        self.assertEqual(salida[0]["red"], "facebook")
        self.assertEqual([e["url"] for e in salida[1:]], ["", ""])  # otra página o con parámetros: no

    def test_maquinista_persona_no_lleva_enlace(self):
        from directorio.management.commands.importar_hipertex import enlaces_validos
        salida = enlaces_validos([{"url": "https://www.facebook.com/marketplace/item/1886722935833397/", "texto": "Vendo recta"}], persona=True)
        self.assertEqual(salida[0]["url"], "")

    def test_pedidos_siguen_solo_con_grupos(self):
        from directorio.management.commands.importar_hipertex import ENLACE_OK
        self.assertIsNone(ENLACE_OK.match("https://www.facebook.com/marketplace/item/1886722935833397/"))
