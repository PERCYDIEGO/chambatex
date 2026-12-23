from io import BytesIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from avisos.models import Pago, Plan
from cuentas.models import Usuario
from sitio.models import Configuracion


def captura():
    buf = BytesIO()
    Image.new("RGB", (40, 40), "red").save(buf, "PNG")
    return SimpleUploadedFile("captura.png", buf.getvalue(), content_type="image/png")


class WhatsappAtencionTests(TestCase):
    def setUp(self):
        cache.clear()
        conf = Configuracion.actual()
        conf.whatsapp_soporte = "987654321"
        conf.save()
        parche = patch("resenas.servicios.pendientes_de", create=True, return_value=0)
        parche.start()
        self.addCleanup(parche.stop)

    def assert_enlace(self, html):
        self.assertIn('class="ico-wa"', html)
        self.assertIn("https://wa.me/51987654321", html)
        self.assertIn("987 654 321", html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn("(abre WhatsApp en una pestaña nueva)", html)

    def test_numero_del_pie_es_enlace_con_icono(self):
        respuesta = self.client.get(reverse("inicio"))
        self.assertEqual(respuesta.status_code, 200)
        # Percy 21-12-2026: en el pie va junto a Facebook y TikTok, con su símbolo y su nombre
        pie = respuesta.content.decode().split('class="redes-pie"', 1)[1].split("</div>", 1)[0]
        self.assertIn(f'href="https://wa.me/51{Configuracion.actual().whatsapp_soporte}"', pie)
        self.assertIn("ico-wa", pie)

    def test_planes_visible_en_navegacion(self):
        html = self.client.get(reverse("inicio")).content.decode()
        # 30-11-2026: menú de abajo Inicio·Buscar·Publicar·Chamba·Mi cuenta; Planes queda arriba y en la Ayuda
        self.assertEqual(html.count('class="nav-planes"'), 1)
        self.assertIn('"Ver planes", "/avisos/planes/"', html)
        self.assertIn('href="/avisos/planes/"', html)

    def test_numero_de_olvide_es_enlace_con_icono(self):
        self.assert_enlace(self.client.get(reverse("cuentas:olvide")).content.decode())

    def test_numero_de_pagar_es_enlace_con_icono(self):
        conf = Configuracion.actual()
        conf.yape_numero = "916165543"
        conf.save()
        plan = Plan.objects.create(codigo="wa20", nombre="20 avisos", precio=10,
                                   avisos=20, dias=30, beneficios="Publica")
        usuario = Usuario.objects.create_user("987654400", "Ana", celular_verificado=True)
        self.client.force_login(usuario)
        self.assert_enlace(self.client.get(reverse("avisos:pagar", args=[plan.codigo])).content.decode())

    def test_numero_de_pago_recibido_es_enlace_con_icono(self):
        usuario = Usuario.objects.create_user("987654401", "Ana", celular_verificado=True)
        plan = Plan.objects.create(codigo="wa30", nombre="Ilimitado", precio=30,
                                   avisos=0, dias=30, beneficios="Publica")
        pago = Pago.objects.create(usuario=usuario, plan=plan, monto=30, captura=captura(),
                                   estado=Pago.Estado.RECHAZADO, nota="Captura ilegible")
        self.client.force_login(usuario)
        html = self.client.get(reverse("avisos:pago_recibido", args=[pago.pk])).content.decode()
        self.assert_enlace(html)
        self.assertIn("necesito%20ayuda%20con%20el%20pago%20rechazado", html)
        self.assertIn("Pago%201", html)
