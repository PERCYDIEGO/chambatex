"""Pedidos de clientes vistos en grupos (Percy 25-11-2026: «todos los leads de clientes», luego «los 3»)."""
import json
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from avisos.models import PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Zona

POST = "https://www.facebook.com/groups/123/posts/456/"


class PedidosVistosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.gamarra, _ = Zona.objects.get_or_create(nombre="Gamarra")

    def _importar(self, filas):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "p.json"
            ruta.write_text(json.dumps(filas), encoding="utf-8")
            call_command("importar_pedidos_clientes", archivo=str(ruta), verbosity=0)

    def _pedido(self, **kw):
        datos = {"ref": f"r{PedidoVisto.objects.count()}", "prendas": "polos", "publicado": timezone.now() - timedelta(hours=3),
                 "whatsapp": "987654321", "enlace": POST, "zona": self.gamarra}
        datos.update(kw)
        return PedidoVisto.objects.create(**datos)

    def _taller(self, cel="955000171"):
        from directorio.models import Perfil
        u = Usuario.objects.create_user(cel, f"Taller {cel}", rol="taller", celular_verificado=True)
        Perfil.objects.create(tipo="taller", nombre=f"Taller {cel}", dueno=u, descripcion="Polos")  # ficha completa
        return u

    def test_lista_de_clientes_sale_del_mas_nuevo_al_mas_viejo(self):
        """Claude 29-11-2026: con annotate(Count) se perdía el orden y salían pedidos de hace 7 días arriba."""
        ahora = timezone.now()
        # se cargan desordenados (como llegan de la importación): el orden debe salir de la fecha, no del id
        self._pedido(ref="v", publicado=ahora - timedelta(days=6))
        self._pedido(ref="n", publicado=ahora - timedelta(hours=1))
        self._pedido(ref="m", publicado=ahora - timedelta(days=2))
        self.client.force_login(self._taller())
        lista = self.client.get("/avisos/?tipo=taller").context["pedidos"]
        self.assertEqual([p.ref for p in lista], ["n", "m", "v"])

    def test_importa_con_enlace_y_whatsapp_y_borra_viejos(self):
        ahora = timezone.localtime()
        viejo = self._pedido(ref="x", publicado=ahora - timedelta(days=9))
        self._importar([
            {"clave": POST, "prendas": ["polos"], "cantidad": 300, "distrito": "Gamarra",
             "fecha": (ahora - timedelta(hours=3)).isoformat(), "enlace": POST, "tel": "987654321"},
            {"clave": "id-2", "prendas": ["shorts"], "fecha": (ahora - timedelta(days=2)).isoformat(),
             "enlace": "https://www.facebook.com/perfil.de.alguien", "tel": "12345"},  # enlace y número no válidos
            {"clave": "id-3", "prendas": ["jeans"], "fecha": (ahora - timedelta(days=12)).isoformat()},  # muy viejo
        ])
        self.assertFalse(PedidoVisto.objects.filter(pk=viejo.pk).exists())
        self.assertEqual(PedidoVisto.objects.count(), 2)
        p = PedidoVisto.objects.get(cantidad=300)
        self.assertEqual((p.zona.nombre, p.whatsapp, p.enlace), ("Gamarra", "987654321", POST))
        self.assertTrue(p.ref.startswith("hipertex:"))
        otro = PedidoVisto.objects.get(prendas="shorts")
        self.assertEqual((otro.whatsapp, otro.enlace), ("", ""))
        # lo que el cliente pidió quitar no vuelve al reimportar
        PedidoVisto.objects.filter(pk=p.pk).update(oculto=True)
        self._importar([{"clave": POST, "prendas": ["polos"], "fecha": (ahora - timedelta(hours=3)).isoformat()}])
        self.assertTrue(PedidoVisto.objects.get(pk=p.pk).oculto)
        self.assertEqual(PedidoVisto.objects.count(), 2)

    def test_visitante_ve_pedidos_sin_numero_y_le_pide_cuenta(self):
        self._pedido(cantidad=1200)
        r = self.client.get("/avisos/?tipo=taller")
        html = r.content.decode()
        self.assertIn(">1</span> cliente buscando taller", html)
        self.assertIn("1,200 prendas", html)
        self.assertIn("Gamarra", html)
        self.assertIn("Hace 3 h", html)
        self.assertIn("Entra para escribirle", html)
        self.assertNotIn("btn-wa", html.split('id="pedidos-titulo"')[1])  # sin verde que lleva a login
        self.assertNotIn("987654321", html)  # el número nunca va en el HTML
        self.assertNotIn(POST, html)  # sin cuenta tampoco el enlace
        self.assertNotIn("Invitar a ChambaTex", html)
        talleres = self.client.get("/talleres/")
        self.assertEqual(talleres.context["pedidos_n"], 1)
        self.assertIn("cliente buscando taller", talleres.content.decode())
        self.assertNotIn("buscando taller en los", self.client.get("/avisos/").content.decode())

    def test_taller_escribe_por_whatsapp_hasta_5_talleres(self):
        p = self._pedido()
        html = None
        for i in range(PedidoVisto.MAX_TALLERES):
            self.client.cookies.clear()  # otro navegador (el cupo se cuenta por navegador)
            self.client.force_login(self._taller(f"95500017{i}"))
            r = self.client.post(f"/contactar/pedido/{p.pk}/")
            self.assertEqual(r.status_code, 302)
            self.assertTrue(r["Location"].startswith("https://wa.me/51987654321?text="))
            self.assertNotIn("ChambaTex", r["Location"])  # no decirle que lo encontramos aquí
        self.assertEqual(PedidoContacto.objects.filter(pedido=p).count(), 5)
        sexto = self._taller("955000189")
        self.client.cookies.clear()
        self.client.force_login(sexto)
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Ya le escribieron 5 talleres", html)
        self.assertNotIn("Sin cupos", html)
        r = self.client.post(f"/contactar/pedido/{p.pk}/")
        self.assertFalse(r["Location"].startswith("https://wa.me"))
        self.assertEqual(PedidoContacto.objects.filter(pedido=p).count(), 5)

    def test_publicacion_e_invitacion(self):
        p = self._pedido()
        self.assertEqual(self.client.post(f"/contactar/pedido/{p.pk}/publicacion/").status_code, 302)  # a login
        self.client.force_login(self._taller())
        r = self.client.post(f"/contactar/pedido/{p.pk}/publicacion/")
        self.assertEqual(r["Location"], POST)
        self.assertEqual(self.client.post(f"/contactar/pedido/{p.pk}/invitar/").status_code, 404)  # solo el equipo
        equipo = Usuario.objects.create_user("955000199", "Equipo", rol="cliente", celular_verificado=True, is_staff=True)
        self.client.force_login(equipo)
        self.assertIn("Invitar a ChambaTex", self.client.get("/avisos/?tipo=taller").content.decode())
        r = self.client.post(f"/contactar/pedido/{p.pk}/invitar/")
        self.assertIn("publicar%20tu%20pedido", r["Location"])
        self.assertIsNotNone(PedidoVisto.objects.get(pk=p.pk).invitado)
        self.assertFalse(self.client.post(f"/contactar/pedido/{p.pk}/invitar/")["Location"].startswith("https://wa.me"))  # una vez

    def test_oculto_no_se_muestra(self):
        self._pedido(oculto=True)
        self.assertEqual(PedidoVisto.resumen()["total"], 0)
        self.assertNotIn("buscando taller en los", self.client.get("/avisos/?tipo=taller").content.decode())

    def test_bloqueo_por_persona_dura_aunque_vuelva_a_publicar(self):
        from django.contrib.admin.sites import site
        from django.test import RequestFactory

        from avisos.models import PedidoBloqueo
        p = self._pedido()
        admin_pv = site._registry[PedidoVisto]
        p.oculto = True
        admin_pv.save_model(RequestFactory().get("/"), p, None, True)
        self.assertEqual(PedidoBloqueo.objects.count(), 1)
        self.assertNotIn("987654321", PedidoBloqueo.objects.get().huella)
        ahora = timezone.localtime()
        self._importar([{"clave": "post-nuevo", "prendas": ["shorts"], "fecha": (ahora - timedelta(hours=1)).isoformat(),
                         "enlace": "https://www.facebook.com/groups/9/posts/9/", "tel": "987654321"}])
        nuevo = PedidoVisto.objects.get(prendas="shorts")
        self.assertTrue(nuevo.oculto)
        self.assertEqual(nuevo.whatsapp, "")
