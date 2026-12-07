"""Claude 07-12-2026 (Percy: «filtros más dinámicos, como teníamos antes en directorio, que pueda filtrar marca y
tipo de máquina»; «Busco taller serían clientes»)."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso, PedidoVisto
from cuentas.models import Usuario
from directorio.models import TipoMaquina, Zona


class FiltrosAvisosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = Usuario.objects.create_user("955000901", "Vende", rol="particular", celular_verificado=True)
        self.zona = Zona.objects.filter(activo=True).first()
        vence = timezone.now() + timedelta(days=10)

        def aviso(titulo, slug, marca):
            return Aviso.objects.create(autor=self.u, tipo="venta", categoria="maquina", titulo=titulo, detalle="x",
                                        tipo_maquina=TipoMaquina.objects.get(slug=slug), marca=marca, zona=self.zona, vence=vence)
        self.recta = aviso("Recta Juki", "recta-automatica", "Juki")
        self.remalle = aviso("Remalladora Siruba", "remalladora", "Siruba")
        self.otra = aviso("Recta Jack", "recta", "Jack")

    def test_recta_incluye_a_sus_hijos_y_marcas_varias(self):
        r = self.client.get("/avisos/", {"tipo": "venta", "tipo_maquina": "recta"}).content.decode()
        self.assertIn(f"/avisos/{self.recta.pk}/", r)  # recta automática es hija de «Recta»
        self.assertIn(f"/avisos/{self.otra.pk}/", r)
        self.assertNotIn(f"/avisos/{self.remalle.pk}/", r)
        r = self.client.get("/avisos/?tipo=venta&marca=Juki&marca=Siruba").content.decode()
        self.assertIn(f"/avisos/{self.recta.pk}/", r)
        self.assertIn(f"/avisos/{self.remalle.pk}/", r)
        self.assertNotIn(f"/avisos/{self.otra.pk}/", r)
        self.assertIn('type="checkbox" name="marca" value="Juki" checked', r)

    def test_panel_con_numero_en_vivo(self):
        r = self.client.get("/avisos/", {"tipo": "venta"})
        self.assertContains(r, 'id="form-filtros"')
        self.assertContains(r, "Tipo de máquina")
        self.assertContains(r, "Ver 3 avisos")
        self.assertEqual(self.client.get("/avisos/", {"tipo": "venta", "marca": "juki", "conteo": "1"}).json(), {"n": 1})

    def test_chip_quita_solo_ese_valor(self):
        r = self.client.get("/avisos/?tipo=venta&marca=Juki&marca=Siruba")
        quitar = {c["valor"]: c["quitar"] for c in r.context["filtros_chips"]}
        self.assertIn("marca=Siruba", quitar["Juki"])
        self.assertNotIn("marca=Juki", quitar["Juki"])


class ClientesFiltrosTests(TestCase):
    """«Busco taller» = Clientes: los pedidos vistos en grupos también se filtran por zona."""

    def test_pedidos_vistos_se_filtran_por_zona(self):
        cache.clear()
        z1, z2 = Zona.objects.filter(activo=True)[:2]
        ahora = timezone.now()
        a = PedidoVisto.objects.create(ref="p1", prendas="polos", cantidad=300, zona=z1, publicado=ahora, enlace="https://fb.com/1")
        b = PedidoVisto.objects.create(ref="p2", prendas="shorts", cantidad=500, zona=z2, publicado=ahora, enlace="https://fb.com/2")
        r = self.client.get("/avisos/", {"tipo": "taller"})
        self.assertContains(r, "Busco taller (clientes)")
        self.assertEqual(r.context["n_resultados"], 2)
        r = self.client.get("/avisos/", {"tipo": "taller", "zona": z1.slug})
        self.assertEqual(r.context["n_resultados"], 1)
        self.assertEqual([p.pk for p in r.context["pedidos"]], [a.pk])
        self.assertNotIn(b.pk, [p.pk for p in r.context["pedidos"]])
