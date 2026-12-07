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


class PestanaClientesTests(TestCase):
    """Percy 25-11-2026: «Clientes» en Buscar = avisos «Busca taller» con cuenta; los importados no cuentan."""

    def setUp(self):
        cache.clear()

    def test_cuenta_solo_avisos_busca_taller_con_autor(self):
        marca = Usuario.objects.create_user("955000161", "Marca Uno", rol="cliente", celular_verificado=True)
        servicios.publicar(marca, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Algodón jersey.")
        r = self.client.get("/talleres/")
        self.assertEqual(r.context["clientes_n"], 1)
        html = r.content.decode()
        # Percy 07-12-2026: Clientes ya no es pestaña del Directorio; queda un enlace claro a Avisos
        self.assertIn('href="/avisos/?tipo=taller"', html)
        self.assertIn("pedido de clientes en Avisos", html)
        self.assertNotIn('<i class="ph ph-t-shirt" aria-hidden="true"></i>Clientes', html)
        lista = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Busco taller: clientes que buscan", lista)
        self.assertIn("Busco taller para 300 polos", lista)
