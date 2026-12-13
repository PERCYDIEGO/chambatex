import sys
from pathlib import Path

from django.test import SimpleTestCase

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "telegram_bot"))
import envio_leads as e  # noqa: E402

PRENDAS = {"polos": "Polos", "jeans": "Jeans"}
ZONAS = {"gamarra": "Gamarra", "san-juan-de-lurigancho": "San Juan de Lurigancho"}


class EnvioLeadsTests(SimpleTestCase):
    def test_numero(self):
        self.assertEqual(e.normalizar_numero("+51 982 878 896"), "982878896")
        self.assertEqual(e.normalizar_numero("982-878-896"), "982878896")
        self.assertEqual(e.normalizar_numero("12345"), "")
        self.assertEqual(e.normalizar_numero("682878896"), "")

    def test_atajo_completo(self):
        w = e.leer_atajo("+51 982 878 896 talleres de polos en gamarra 10", PRENDAS, ZONAS)
        self.assertEqual((w["tel"], w["tipo"], w["prenda"], w["zona"], w["cantidad"]),
                         ("982878896", "talleres", "polos", "gamarra", 10))

    def test_atajo_tope_de_cantidad(self):
        w = e.leer_atajo("982878896 maquinistas 99", PRENDAS, ZONAS)
        self.assertEqual((w["tipo"], w["cantidad"]), ("maquinistas", e.MAX_POR_ENVIO))

    def test_atajo_sin_numero(self):
        self.assertEqual(e.leer_atajo("talleres de polos", PRENDAS, ZONAS), {})

    def test_mensaje_sin_celulares(self):
        w = {"tel": "982878896", "tipo": "talleres", "prenda": "polos", "zona": "gamarra"}
        txt = e.mensaje_whatsapp(w, [{"titulo": "Taller A", "lugar": "Gamarra", "url": "https://www.chambatex.pe/talleres/a/"}],
                                 PRENDAS, ZONAS)
        self.assertIn("1 talleres de polos en Gamarra", txt)
        self.assertIn("https://www.chambatex.pe/talleres/a/", txt)
        self.assertNotIn("982878896", txt)
