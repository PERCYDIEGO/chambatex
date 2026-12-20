from unittest.mock import patch

from django.test import TestCase


class CouncilUxTests(TestCase):
    def test_planes_explican_cupo_semanal_por_tipo(self):
        with patch("avisos.views.servicios.pedidos_gratis_semana", return_value=3), \
             patch("avisos.views.servicios.en_lanzamiento", return_value=True):
            response = self.client.get("/avisos/planes/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cupo de lanzamiento hasta el 27/12/2026. Después, 1 cada 7 días.")
        self.assertContains(response, "3 contactos por WhatsApp cada 7 días en pedidos de grupos", count=2)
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
        self.assertContains(response, "Revisa la prenda y la cantidad antes de cotizar")

    def test_buscar_para_comprar_ofrece_ventas_y_publicar_necesidad(self):
        response = self.client.get("/buscar/", {"q": "compro remalladora"}, follow=True)
        self.assertIn("tipo=venta&categoria=maquina", response.redirect_chain[0][0])
        self.assertContains(response, "Máquinas textiles en venta")
        self.assertContains(response, "Publicar que busco una máquina")
        self.assertContains(response, "noindex")

    def test_venta_de_maquinas_indexa_categoria_base_con_oferta(self):
        from avisos.models import Aviso
        from django.contrib.auth import get_user_model

        persona = get_user_model().objects.create_user(celular="900000901", nombre="Tienda QA",
                                                       password="clave-prueba-chambatex")
        Aviso.objects.create(autor=persona, tipo="venta", categoria="maquina", estado=Aviso.Estado.ACTIVO,
                             titulo="Remalladora industrial", detalle="Buen estado")
        response = self.client.get("/avisos/?tipo=venta&categoria=maquina")
        self.assertContains(response, "Máquinas textiles en venta")
        self.assertNotContains(response, 'name="robots"')
        self.assertContains(self.client.get("/sitemap.xml"), "tipo=venta&amp;categoria=maquina")
        self.assertContains(self.client.get("/avisos/?tipo=venta&categoria=maquina&q=remalladora"), 'name="robots"')

    def test_bordado_sin_fichas_ofrece_fuente_alternativa(self):
        response = self.client.get("/buscar/", {"q": "bordado"}, follow=True)
        self.assertContains(response, "Ver avisos de servicios")
        self.assertContains(response, "Pedir cotización")
