"""Pruebas del módulo Armado de Prendas - ChambaTex."""

from django.test import TestCase, Client
from django.urls import reverse

from armado.models import PrendaArmado, OperacionArmado, RecetaPrenda, RecetaOperacion, CostoOperacion
from directorio.models import Prenda


class ArmadoViewsTest(TestCase):

    def setUp(self):
        self.client = Client()

        # Prenda de catálogo ChambaTex
        prenda_cat = Prenda.objects.create(nombre="Polo básico", slug="polo-basico", orden=1)

        # Prenda de armado
        self.prenda_armado = PrendaArmado.objects.create(
            codigo="polo-basico",
            prenda_catalogo=prenda_cat,
            orden=1,
            descripcion="Polo básico en tejido de punto"
        )

        # Receta con precio de maquilaje S/ 2.50
        self.receta = RecetaPrenda.objects.create(
            prenda=self.prenda_armado,
            total_operaciones=5,
            costo_referencia_total=2.50
        )

    def test_armado_index_view(self):
        """La vista principal debe responder 200 y mostrar el precio de maquilaje."""
        url = reverse('armado:index')
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Armado de Prendas')
        self.assertContains(response, 'Polo básico')
        self.assertContains(response, '2.50')  # Precio de maquilaje S/ 2.50

    def test_armado_detalle_view(self):
        """La vista de detalle debe responder 200 y mostrar costo_maquilaje."""
        url = reverse('armado:detalle', kwargs={'codigo': 'polo-basico'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Polo básico')
        self.assertContains(response, '2.50')  # Precio de maquilaje S/ 2.50

    def test_armado_calculadora_view(self):
        """La vista calculadora debe responder 200 y mostrar costo_maquilaje."""
        url = reverse('armado:calculadora', kwargs={'codigo': 'polo-basico'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Polo básico')
        self.assertContains(response, '2.50')  # Precio de maquilaje S/ 2.50
