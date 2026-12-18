from unittest.mock import patch

from django.test import TestCase


class CouncilUxTests(TestCase):
    def test_planes_explican_cupo_semanal_por_tipo(self):
        with patch("avisos.views.servicios.pedidos_gratis_semana", return_value=3), \
             patch("avisos.views.servicios.en_lanzamiento", return_value=True):
            response = self.client.get("/avisos/planes/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cupo semanal equivalente a 3 contactos por WhatsApp")
        self.assertContains(response, "Por lanzamiento equivale a 3 contactos hasta el 27/12/2026; después, 1.")
        self.assertContains(response, "Cupo semanal equivalente a 3 contactos por WhatsApp", count=2)
        self.assertContains(response, "El plan Ilimitado pagado no tiene tope semanal")
        self.assertContains(response, "Durante la prueba, el cupo semanal equivale a 3 contactos por WhatsApp")
        self.assertContains(response, "En la prueba, el cupo para pedidos de grupos equivale a 3 contactos por WhatsApp cada 7 días")

    def test_precios_sin_datos_no_promete_cifras(self):
        response = self.client.get("/precios/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aún no hay precios de referencia confirmados en esta sección.")
        self.assertContains(response, "Pedir una cotización")

    def test_lista_clientes_tiene_nombre_diferente_al_busco_taller(self):
        response = self.client.get("/avisos/?tipo=taller")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pedidos de clientes")
        self.assertContains(response, "buscan quién les confeccione")
