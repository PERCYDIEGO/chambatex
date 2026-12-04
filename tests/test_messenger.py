"""Percy 01-12-2026: el botón de Facebook abre directo el Messenger del maquinista con el mensaje listo."""
from datetime import date
from urllib.parse import unquote

from django.test import TestCase

from cuentas.models import Usuario
from directorio.models import Perfil


class MessengerTests(TestCase):
    def setUp(self):
        self.p = Perfil.objects.create(tipo="maquinista", nombre="Rosa", origen="importado", ultimo_anuncio=date.today(),
                                       facebook_nombre="Rosa Quispe", facebook_perfil="https://www.facebook.com/100012345678")
        self.u = Usuario.objects.create_user("987650001", "Taller Sol", password="clave-segura-123")
        self.client.force_login(self.u)
        self.ruta = f"/contactar/facebook/{self.p.pk}/"

    def test_post_abre_messenger_con_mensaje(self):
        self.assertTrue(self.p.tiene_facebook)
        r = self.client.post(self.ruta)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith("https://m.me/100012345678?text="))
        texto = unquote(r["Location"])
        self.assertIn("buscando trabajo", texto)
        self.assertIn("Soy Taller Sol.", texto)
        self.assertNotIn("Rosa", texto)  # su nombre de Facebook puede no ser el suyo

    def test_profile_php(self):
        Perfil.objects.filter(pk=self.p.pk).update(facebook_perfil="https://www.facebook.com/profile.php?id=100099")
        self.assertTrue(self.client.post(self.ruta)["Location"].startswith("https://m.me/100099?text="))

    def test_get_tras_login_vuelve_a_la_ficha_sin_abrir(self):
        r = self.client.get(self.ruta)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].endswith("#contactar"))
        self.assertFalse(self.u.contactos.exists() if hasattr(self.u, "contactos") else False)

    def test_ficha_trae_mensaje_para_copiar(self):
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, "data-copiar-fb=")
        self.assertContains(r, "Ofrecerle trabajo por Messenger")
