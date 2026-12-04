"""Llegada desde el video de un grupo (Percy 03-12-2026): un solo paso claro según el video."""
from django.test import TestCase


class LlegadaVideoTests(TestCase):
    def test_cada_video_muestra_su_paso(self):
        casos = [("/w/personal/", "¿Buscas personal para tu taller?", "/avisos/nuevo/?tipo=personal"),
                 ("/w/taller/", "¿Necesitas un taller para tu ropa?", "/avisos/nuevo/?tipo=taller"),
                 ("/w/chamba/", "¿Buscas chamba?", "/cuenta/crear-cuenta/"),
                 ("/w/maquinas/", "¿Buscas una máquina?", "/avisos/nuevo/?tipo=compra"),
                 ("/f/vender/", "¿Vendes tu máquina?", "/avisos/nuevo/?tipo=venta")]
        for corto, titulo, enlace in casos:
            r = self.client.get(corto, follow=True)
            self.assertEqual(r.status_code, 200, corto)
            self.assertContains(r, titulo)
            self.assertContains(r, enlace)

    def test_sin_video_no_sale(self):
        self.assertNotContains(self.client.get("/maquinistas/"), 'class="llegada')
        self.assertNotContains(self.client.get("/maquinistas/?utm_campaign=otra"), 'class="llegada')
