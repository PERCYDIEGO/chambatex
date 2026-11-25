"""Pedidos de clientes vistos en grupos: resumen anónimo, sin contacto (Percy + council 25-11-2026)."""
import json
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from avisos.models import PedidoVisto
from cuentas.models import Usuario
from directorio.models import Zona


class PedidosVistosTests(TestCase):
    def setUp(self):
        cache.clear()
        Zona.objects.get_or_create(nombre="Gamarra")

    def _importar(self, filas):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "p.json"
            ruta.write_text(json.dumps(filas), encoding="utf-8")
            call_command("importar_pedidos_clientes", archivo=str(ruta), verbosity=0)

    def test_importa_resumen_sin_datos_personales_y_borra_viejos(self):
        ahora = timezone.localtime()
        viejo = PedidoVisto.objects.create(ref="x", prendas="casacas", publicado=ahora - timedelta(days=9))
        self._importar([
            {"clave": "https://www.facebook.com/groups/1/posts/2/", "prendas": ["polos"], "cantidad": 300,
             "distrito": "Gamarra", "fecha": (ahora - timedelta(hours=3)).isoformat()},
            {"clave": "id-2", "prendas": ["shorts", "polos"], "cantidad": None, "distrito": "",
             "fecha": (ahora - timedelta(days=2)).isoformat()},
            {"clave": "id-3", "prendas": ["jeans"], "fecha": (ahora - timedelta(days=12)).isoformat()},  # muy viejo
        ])
        self.assertFalse(PedidoVisto.objects.filter(pk=viejo.pk).exists())
        self.assertEqual(PedidoVisto.objects.count(), 2)
        p = PedidoVisto.objects.get(cantidad=300)
        self.assertEqual(p.zona.nombre, "Gamarra")
        self.assertTrue(p.ref.startswith("hipertex:"))  # huella, nunca la url
        self.assertNotIn("facebook", p.ref)
        self._importar([{"clave": "id-2", "prendas": ["shorts"], "fecha": (ahora - timedelta(days=2)).isoformat()}])
        self.assertEqual(PedidoVisto.objects.count(), 2)  # no duplica
        self.assertEqual(PedidoVisto.resumen()["total"], 2)

    def test_se_ven_en_clientes_y_talleres_sin_contacto(self):
        PedidoVisto.objects.create(ref="a", prendas="polos, shorts", cantidad=300, publicado=timezone.now() - timedelta(hours=5),
                                   zona=Zona.objects.get(nombre="Gamarra"))
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn(">1</span> pedido de confección en los últimos 7 días", html)
        self.assertIn("Polos, shorts", html)
        self.assertIn("300 a 1,000 prendas", html)
        self.assertIn("Zona sin decir", html)  # la combinación sale 1 vez: no se muestra Gamarra
        self.assertNotIn(" h<", html)
        self.assertIn("no se les puede escribir desde aquí", html)
        self.assertIn("Publicar mi pedido gratis", html)
        self.assertNotIn("contactar", html.split('id="pedidos-titulo"')[1].split("</section>")[0])
        talleres = self.client.get("/talleres/")
        self.assertEqual(talleres.context["pedidos_n"], 1)
        self.assertIn("pedido de confección en los últimos 7 días", talleres.content.decode())
        self.assertNotIn("pedido de confección", self.client.get("/avisos/").content.decode())  # solo en «Busca taller»

    def test_taller_ve_completar_ficha(self):
        PedidoVisto.objects.create(ref="b", prendas="polos", publicado=timezone.now())
        taller = Usuario.objects.create_user("955000171", "Taller Uno", rol="taller", celular_verificado=True)
        self.client.force_login(taller)
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Completar mi ficha", html)
        self.assertIn("Destacar mi ficha", html)
        self.assertNotIn("Publicar mi pedido gratis", html)
