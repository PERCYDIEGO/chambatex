"""Percy 03-12-2026: «haz las pruebas sobre el máximo de solicitudes por cliente» (pedidos sin WhatsApp)."""
from django.core.cache import cache
from django.test import TestCase
from datetime import timedelta

from django.utils import timezone

from avisos.models import PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Perfil


class MaxTalleresMessengerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p = PedidoVisto.objects.create(prendas="polos", enlace="https://www.facebook.com/groups/1/posts/2/",
                                            facebook="https://www.facebook.com/ana.cliente", publicado=timezone.now() - timedelta(hours=3),
                                            ref="fb1")

    def _taller(self, cel):
        u = Usuario.objects.create_user(cel, f"Taller {cel}", rol="taller", celular_verificado=True)
        Perfil.objects.create(tipo="taller", nombre=f"Taller {cel}", dueno=u, descripcion="Polos")
        return u

    def test_messenger_y_comentario_llegan_hasta_5_talleres(self):
        for i in range(PedidoVisto.MAX_TALLERES):
            self.client.cookies.clear()
            self.client.force_login(self._taller(f"95510017{i}"))
            url = (f"/contactar/pedido-messenger/{self.p.pk}/" if i % 2 == 0
                   else f"/contactar/pedido/{self.p.pk}/publicacion/")
            r = self.client.post(url)
            self.assertEqual(r.status_code, 302)
            self.assertTrue(r["Location"].startswith(("https://m.me/", "https://www.facebook.com/")), r["Location"])
        self.assertEqual(PedidoContacto.objects.filter(pedido=self.p).count(), 5)
        # el que ya escribió puede volver sin gastar otro
        self.client.cookies.clear()
        self.client.force_login(Usuario.objects.get(celular="955100170"))
        r = self.client.post(f"/contactar/pedido-messenger/{self.p.pk}/")
        self.assertTrue(r["Location"].startswith("https://m.me/"))
        self.assertEqual(PedidoContacto.objects.filter(pedido=self.p).count(), 5)
        # el sexto ya no puede y la tarjeta se lo dice
        self.client.cookies.clear()
        self.client.force_login(self._taller("955100189"))
        html = self.client.get(f"/avisos/pedido/{self.p.pk}/").content.decode()
        self.assertIn("Ya le escribieron 5 talleres", html)
        self.assertNotIn("Escribirle por Messenger", html)
        for url in (f"/contactar/pedido-messenger/{self.p.pk}/", f"/contactar/pedido/{self.p.pk}/publicacion/"):
            r = self.client.post(url)
            self.assertFalse(r["Location"].startswith(("https://m.me/", "https://www.facebook.com/")))
        self.assertEqual(PedidoContacto.objects.filter(pedido=self.p).count(), 5)

    def test_tarjeta_muestra_cuantos_le_escribieron(self):
        for i in range(2):
            self.client.cookies.clear()
            self.client.force_login(self._taller(f"95510027{i}"))
            self.client.post(f"/contactar/pedido-messenger/{self.p.pk}/")
        self.client.cookies.clear()
        self.client.force_login(self._taller("955100299"))
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Le escribieron 2 de 5 talleres", html)
