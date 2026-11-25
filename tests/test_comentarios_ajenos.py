"""Percy 25-11-2026: un taller que comentó en el post de un cliente no debe mostrar la foto ni el enlace de ESE post
como «su anuncio». El exportador los quita (salen en 2+ fichas) y el importador conserva solo su comentario."""
from django.test import TestCase

from directorio.management.commands.importar_hipertex import enlaces_validos


class ComentarioEnPostAjenoTests(TestCase):
    def test_comentario_sin_enlace_ni_foto_conserva_su_texto(self):
        salida = enlaces_validos([{"url": "", "img": "", "texto": "Taller en Carabayllo km 19", "fecha": "2026-11-24 13:03"}])
        self.assertEqual(len(salida), 1)
        self.assertEqual(salida[0]["url"], "")
        self.assertEqual(salida[0]["img"], "")
        self.assertIn("Carabayllo", salida[0]["texto"])

    def test_sin_texto_enlace_ni_foto_se_descarta(self):
        self.assertEqual(enlaces_validos([{"url": "", "img": "", "texto": "  "}]), [])
