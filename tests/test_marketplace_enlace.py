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

    def test_maquinista_persona_lleva_enlace(self):
        # Percy 01-12-2026 («para todos»): las personas también llevan el enlace a su post; el texto sigue tapado
        from directorio.management.commands.importar_hipertex import enlaces_validos
        salida = enlaces_validos([{"url": "https://www.facebook.com/marketplace/item/1886722935833397/", "texto": "Vendo recta 987654321"}], persona=True)
        self.assertEqual(salida[0]["url"], "https://www.facebook.com/marketplace/item/1886722935833397/")
        self.assertNotIn("987654321", salida[0]["texto"])

    def test_pedidos_siguen_solo_con_grupos(self):
        from directorio.management.commands.importar_hipertex import ENLACE_OK
        self.assertIsNone(ENLACE_OK.match("https://www.facebook.com/marketplace/item/1886722935833397/"))


class SeudonimoFacebookTests(TestCase):
    """Percy 01-12-2026: el participante anónimo de un grupo («TaupeRadish2851») no tiene perfil al que escribir."""

    def test_seudonimo_sin_boton_fb_y_con_enlace_al_post(self):
        from datetime import date
        from directorio.models import Perfil
        post = "https://www.facebook.com/groups/3532780800192612/posts/4207095196094499/"
        p = Perfil.objects.create(tipo="maquinista", nombre="Maquinista de ayudante", origen="importado", anuncios=1,
                                  ultimo_anuncio=date.today(), facebook_nombre="TaupeRadish2851",
                                  facebook_perfil="https://www.facebook.com/1730929505036434",
                                  enlaces=[{"url": post, "red": "facebook", "fecha": "2026-11-27 10:59",
                                            "texto": "Busco chamba como habilitador"}])
        self.assertFalse(p.tiene_facebook)
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertNotIn("TaupeRadish2851", html)
        self.assertIn("Respóndele en su publicación", html)
        self.assertIn(f'href="{post}"', html)

    def test_nombre_real_sigue_con_facebook(self):
        from datetime import date
        from directorio.models import Perfil
        p = Perfil(tipo="maquinista", nombre="x", origen="importado", ultimo_anuncio=date.today(),
                   facebook_nombre="Rosa Quispe", facebook_perfil="https://www.facebook.com/100012345678")
        self.assertTrue(p.tiene_facebook)
