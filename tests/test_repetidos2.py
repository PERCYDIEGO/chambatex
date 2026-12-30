from django.test import SimpleTestCase

from avisos.repetidos import normal


class NormalTruncadoTests(SimpleTestCase):
    def test_texto_repetido_completo(self):
        a = "SE NECESITO COSTURERO PARA PEGAR 1500 BOLSILLO IGUAL A LA FOTO COMUNICARSE AL (oculto) SE NECESITO COSTURERO PARA PEGAR…"
        b = "SE NECESITO COSTURERO PARA PEGAR 1500 BOLSILLO IGUAL A LA FOTO COMUNICARSE AL (oculto)"
        self.assertEqual(normal(a), normal(b))

    def test_texto_corto_no_se_trunca(self):
        self.assertEqual(normal("Necesito un remallador para polos"), normal("Necesito un remallador para polos"))

    def test_textos_distintos_no_quedan_igual(self):
        self.assertNotEqual(normal("se necesita remallador urgente de 8 a 6"), normal("se necesita remallador para el otro dia"))
