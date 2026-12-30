"""La dirección web de una ficha se elige con dos consultas fijas, por más nombres repetidos que haya."""
from django.test import TestCase

from directorio.models import Perfil, SlugAnterior


class SlugLibre(TestCase):
    def crear(self, n, nombre="Costura"):
        return [Perfil.objects.create(tipo="taller", nombre=nombre) for _ in range(n)]

    def test_numera_sin_repetir_y_con_consultas_fijas(self):
        fichas = self.crear(12)
        self.assertEqual([p.slug for p in fichas], ["costura"] + [f"costura-{i}" for i in range(2, 13)])
        nueva = Perfil(tipo="taller", nombre="Costura")
        with self.assertNumQueries(2):
            self.assertEqual(nueva._slug_libre(), "costura-13")

    def test_respeta_direcciones_antiguas_y_no_confunde_prefijos(self):
        self.crear(1, "Costura Lima")
        self.assertEqual(Perfil(tipo="taller", nombre="Costura")._slug_libre(), "costura")
        otra = self.crear(1, "Bordados")[0]
        SlugAnterior.objects.create(slug="costura", perfil=otra)
        self.assertEqual(Perfil(tipo="taller", nombre="Costura")._slug_libre(), "costura-2")
        otra.nombre = "Costura"
        self.assertEqual(otra._slug_libre(), "costura")  # la suya antigua sí la puede volver a usar
