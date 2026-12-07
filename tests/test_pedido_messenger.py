"""Claude 02-12-2026 (Percy): pedidos de clientes sin WhatsApp → Messenger / comentario con mensaje listo."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Perfil, Zona


class PedidoMessengerTests(TestCase):
    def setUp(self):
        cache.clear()
        zona, _ = Zona.objects.get_or_create(nombre="Gamarra", slug="gamarra")
        self.u = Usuario.objects.create_user("961000777", "Taller QA", password="Costura2026", rol="taller",
                                             celular_verificado=True)
        Perfil.objects.create(tipo="taller", nombre="Taller QA", dueno=self.u, descripcion="Confecciono polos")
        self.p = PedidoVisto.objects.create(ref="msg1", prendas="polos", zona=zona,
                                            publicado=timezone.now() - timedelta(hours=2),
                                            facebook="https://www.facebook.com/profile.php?id=1000123456789",
                                            enlace="https://www.facebook.com/groups/gamarra/posts/123456/")

    def test_abre_messenger_con_mensaje_y_toma_cupo(self):
        self.client.force_login(self.u)
        r = self.client.post(f"/contactar/pedido-messenger/{self.p.pk}/")
        self.assertTrue(r["Location"].startswith("https://m.me/1000123456789?text=Hola"))
        self.assertTrue(PedidoContacto.objects.filter(pedido=self.p, usuario=self.u).exists())

    def test_lista_muestra_botones_sin_perfil_en_html(self):
        self.client.force_login(self.u)
        self.assertNotContains(self.client.get("/avisos/?tipo=taller"), "1000123456789")
        r = self.client.get(f"/avisos/pedido/{self.p.pk}/")
        self.assertContains(r, "Escribirle por Messenger")
        self.assertContains(r, "Comentar en su publicación")
        self.assertNotContains(r, "1000123456789")

    def test_perfil_invalido_da_404(self):
        PedidoVisto.objects.filter(pk=self.p.pk).update(facebook="https://otra.web/x")
        self.client.force_login(self.u)
        self.assertEqual(self.client.post(f"/contactar/pedido-messenger/{self.p.pk}/").status_code, 404)
