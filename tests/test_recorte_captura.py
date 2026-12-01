"""Claude 01-12-2026: la captura de una foto en la galería del celular se recorta a la foto; lo demás no se toca."""
from django.test import SimpleTestCase
from PIL import Image, ImageDraw

from directorio.fotos_anuncio import recortar_captura


class RecorteCapturaTests(SimpleTestCase):
    def test_captura_de_galeria_queda_solo_la_foto(self):
        im = Image.new("RGB", (300, 640), "white")  # barra de estado y botones blancos
        d = ImageDraw.Draw(im)
        d.rectangle((0, 50, 300, 130), fill="black")   # franja negra de arriba
        for y in range(130, 400):                        # la foto: con textura
            d.line((0, y, 300, y), fill=(120 + y % 60, 110, 100 + (y * 7) % 90))
        d.rectangle((0, 400, 300, 560), fill="black")  # franja negra de abajo
        r = recortar_captura(im)
        self.assertLess(r.size[1], 300)
        self.assertGreater(r.size[1], 240)

    def test_imagen_sin_franjas_no_cambia(self):
        im = Image.new("RGB", (420, 304), (220, 40, 60))
        self.assertEqual(recortar_captura(im).size, im.size)

    def test_foto_oscura_de_noche_no_se_corta_entera(self):
        im = Image.new("RGB", (300, 640), "black")
        self.assertEqual(recortar_captura(im).size, im.size)
