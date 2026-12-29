"""Percy 28-12-2026: ícono según la prenda en clientes sin foto, e imagen original del lead solo para el equipo."""
import tempfile

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.test import TestCase, override_settings
from django.utils import timezone

from avisos.models import PedidoVisto
from avisos.templatetags.pedidos import icono_pedido
from cuentas.models import Usuario


class IconoPedidoTests(TestCase):
    def test_cada_prenda_su_icono(self):
        for prendas, icono in (("shorts", "ico-prenda"), ("faldas, polos", "ico-prenda"), ("pantalones", "ph-pants"),
                               ("polos, shorts", "ph-t-shirt"), ("deportiva, vestidos", "ph-dress"),
                               ("deportiva", "ph-person-simple-run"), ("ojal y botón, camisas", "ph-shirt-folded"),
                               ("confección", "ph-needle"), ("corte, acabados", "ph-needle")):
            self.assertIn(icono, icono_pedido(PedidoVisto(prendas=prendas)), prendas)


class CapturaOriginalTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        conf = override_settings(STORAGES={**settings.STORAGES, "privado": {
            "BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": tmp.name}}})
        conf.enable()
        self.addCleanup(conf.disable)
        self.p = PedidoVisto.objects.create(ref="r1", prendas="shorts", publicado=timezone.now(), whatsapp="987654321",
                                            enlace="https://www.facebook.com/groups/1/posts/2/")
        self.url = f"/avisos/pedido/{self.p.pk}/"
        self.original = f"/privado/leads/pedido-{self.p.pk}.webp"

    def entrar(self, celular, **mas):
        self.client.force_login(Usuario.objects.create_user(celular, "Ana", rol="taller", celular_verificado=True, **mas))

    def test_equipo_ve_la_imagen_en_vez_del_post(self):
        self.entrar("955100170", is_staff=True)
        r = self.client.get(self.url)
        self.assertContains(r, "ver post")  # sin imagen guardada queda el enlace a su publicación
        self.assertNotContains(r, self.original)
        storages["privado"].save(f"leads/pedido-{self.p.pk}.webp", ContentFile(b"x"))
        r = self.client.get(self.url)
        self.assertContains(r, self.original)
        self.assertNotContains(r, "ver post")

    def test_los_demas_no_la_ven(self):
        storages["privado"].save(f"leads/pedido-{self.p.pk}.webp", ContentFile(b"x"))
        self.assertNotContains(self.client.get(self.url), "/privado/")
        self.entrar("955100171")
        self.assertNotContains(self.client.get(self.url), "/privado/")
        self.assertEqual(self.client.get(self.original).status_code, 302)
