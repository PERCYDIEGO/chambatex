"""Percy 13-12-2026: un taller importado sin prendas ni máquinas se titula «Taller de confección en <zona>», no
«Taller sin categoría»: así lo busca la gente y no parece una ficha incompleta."""
from django.test import TestCase

from directorio.models import Perfil, Tipo, Zona


class TituloTallerTests(TestCase):
    def test_taller_sin_prendas_ni_maquinas(self):
        z = Zona.objects.filter(activo=True).first()
        p = Perfil.objects.create(tipo=Tipo.TALLER, nombre="x", zona=z, origen=Perfil.Origen.IMPORTADO)
        self.assertEqual(p.titulo_publico, f"Taller de confección en {z.nombre}")
