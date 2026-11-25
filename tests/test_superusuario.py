"""Percy 25-11-2026: el superusuario no tiene límites (publicar n avisos, responder, reseñar, contactar)."""
from django.core.cache import cache
from django.test import TestCase

from avisos import servicios
from avisos.models import Aviso
from cuentas.models import Usuario
from sitio.limites import excede_usuario


class SuperusuarioSinLimitesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = Usuario.objects.create_superuser("900000001", "Percy Admin", password="x-clave-larga-1")
        self.ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)

    def test_publica_muchos_avisos_sin_plan(self):
        for i in range(5):
            servicios.publicar(self.admin, tipo=Aviso.Tipo.PERSONAL, titulo=f"Busco remalladora {i}",
                               detalle="Para polos, pago semanal.")
        self.assertEqual(Aviso.objects.filter(autor=self.admin).count(), 5)
        self.assertTrue(servicios.cupo(self.admin).puede)

    def test_usuario_normal_sigue_con_un_aviso_gratis(self):
        servicios.publicar(self.ana, tipo=Aviso.Tipo.PERSONAL, titulo="Busco remalladora",
                           detalle="Para polos, pago semanal.")
        self.assertFalse(servicios.cupo(self.ana).puede)

    def test_frenos_por_usuario_no_aplican(self):
        self.assertFalse(any(excede_usuario(self.admin, "aviso", 2, 60) for _ in range(10)))
        self.assertTrue(any(excede_usuario(self.ana, "aviso", 2, 60) for _ in range(10)))

    def test_ve_estadisticas_como_plan_pagado(self):
        self.assertTrue(servicios.tiene_estadisticas(self.admin))
        self.assertTrue(servicios.plan_pagado_vigente(self.admin))
        self.assertFalse(servicios.plan_pagado_vigente(self.ana))
