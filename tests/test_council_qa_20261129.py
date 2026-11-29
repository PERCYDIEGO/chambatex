"""Revisión integral + council (Claude 29-11-2026): fugas de cupo, ofertas, prueba gratis y chat."""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos import servicios
from avisos.models import Aviso, PedidoContacto, PedidoVisto, Plan, Suscripcion
from chat.models import Propuesta
from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario
from directorio.models import Perfil
from sitio.models import Beneficio
from tests import test_pedidos_vistos as tpv  # módulo, no la clase: si no, sus pruebas se corren dos veces


class _ConPedidos(TestCase):
    """Reusa los ayudantes de test_pedidos_vistos sin volver a correr sus pruebas."""
    setUp = tpv.PedidosVistosTests.setUp
    _importar = tpv.PedidosVistosTests._importar
    _pedido = tpv.PedidosVistosTests._pedido
    _taller = tpv.PedidosVistosTests._taller


class CupoNoSeLiberaAlBorrarPedidos(_ConPedidos):
    def test_pedido_viejo_contactado_sigue_contando_sin_datos_personales(self):
        taller = self._taller()
        viejo = self._pedido(ref="v", publicado=timezone.now() - timedelta(days=8))
        PedidoContacto.objects.create(pedido=viejo, usuario=taller, creado=timezone.now() - timedelta(days=2))
        sin_contacto = self._pedido(ref="s", publicado=timezone.now() - timedelta(days=9))
        antes = servicios.acceso_pedidos(taller).restantes
        self._importar([])
        self.assertFalse(PedidoVisto.objects.filter(pk=sin_contacto.pk).exists())
        viejo.refresh_from_db()
        self.assertEqual((viejo.whatsapp, viejo.enlace, viejo.oculto), ("", "", True))  # Ley 29733: sin número
        self.assertEqual(servicios.acceso_pedidos(taller).restantes, antes)  # el cupo NO vuelve antes de tiempo
        # cuando el contacto ya tiene más de 7 días, el pedido se borra del todo
        PedidoContacto.objects.filter(pedido=viejo).update(creado=timezone.now() - timedelta(days=8))
        self._importar([])
        self.assertFalse(PedidoVisto.objects.filter(pk=viejo.pk).exists())


class OfertaNoSeGastaConElFreno(_ConPedidos):
    def _con_oferta(self):
        taller = self._taller()
        Beneficio.objects.create(usuario=taller, tipo=Beneficio.Tipo.CONTACTOS, cantidad=2,
                                 vence=timezone.now() + timedelta(days=7))
        self.client.force_login(taller)
        return taller

    def test_freno_diario_no_gasta_la_oferta(self):
        taller = self._con_oferta()
        p = self._pedido()
        with mock.patch("directorio.contacto.excede_usuario", return_value=True):
            self.client.post(f"/contactar/pedido/{p.pk}/")
        self.assertEqual(Beneficio.disponibles(taller, Beneficio.Tipo.CONTACTOS), 2)
        self.assertFalse(PedidoContacto.objects.exists())

    def test_cliente_sin_respuesta_48h_no_gasta_la_oferta(self):
        taller = self._con_oferta()
        p = self._pedido(publicado=timezone.now() - timedelta(hours=60))
        self.client.post(f"/contactar/pedido/{p.pk}/")
        self.assertEqual(Beneficio.disponibles(taller, Beneficio.Tipo.CONTACTOS), 2)
        self.assertTrue(PedidoContacto.objects.get(pedido=p).gratis_sin_respuesta)


class PruebaYAvisos(TestCase):
    def setUp(self):
        cache.clear()
        self.u = Usuario.objects.create_user("955000191", "Taller Prueba", rol="taller", celular_verificado=True)

    def test_texto_de_la_prueba_no_dice_plan_ilimitado_activo(self):
        plan = Plan.objects.create(codigo="ilim-qa", nombre="Ilimitado", precio=30, avisos=None, dias=30, beneficios="x")
        Suscripcion.objects.create(usuario=self.u, plan=plan, avisos_restantes=None, es_prueba=True,
                                   vence=timezone.now() + timedelta(days=7))
        texto = servicios.cupo(self.u).texto
        self.assertIn("Prueba gratis hasta el", texto)
        self.assertIn("3 clientes por semana", texto)

    def test_aviso_de_oferta_no_impide_reactivar_el_gratis(self):
        b = Beneficio.objects.create(usuario=self.u, tipo=Beneficio.Tipo.AVISOS, cantidad=1,
                                     vence=timezone.now() + timedelta(days=7))
        ahora = timezone.now()
        Aviso.objects.create(autor=self.u, tipo=Aviso.Tipo.PERSONAL, titulo="De oferta", detalle="x", beneficio=b,
                             creado=ahora, vence=ahora + timedelta(days=15))
        pausado = Aviso.objects.create(autor=self.u, tipo=Aviso.Tipo.PERSONAL, titulo="Gratis", detalle="x",
                                       estado=Aviso.Estado.PAUSADO, creado=ahora, vence=ahora + timedelta(days=15))
        self.assertTrue(servicios.cupo(self.u).puede)
        self.assertTrue(servicios.puede_reactivar(self.u, pausado).puede)


class ChatReglas(TestCase):
    def setUp(self):
        cache.clear()
        self.marca = Usuario.objects.create_user("955000192", "Marca QA", rol="cliente", celular_verificado=False)
        self.taller = Usuario.objects.create_user("955000193", "Taller QA", rol="taller", celular_verificado=True)
        self.ficha = Perfil.objects.create(tipo="taller", nombre="Taller QA", dueno=self.taller)

    def test_responder_pide_celular_verificado(self):
        conv, _, _ = obtener_o_crear_directa(self.taller, self.marca, perfil=self.ficha)
        prop = Propuesta.objects.create(conversacion=conv, autor=self.taller, que="Polos", cantidad=10,
                                        precio_unitario=5, total=50)
        self.client.force_login(self.marca)
        r = self.client.post(f"/chat/propuesta/{prop.pk}/responder/", {"accion": "aceptar"})
        self.assertIn("/cuenta/verificar-celular/", r["Location"])
        prop.refresh_from_db()
        self.assertEqual(prop.estado, Propuesta.Estado.PENDIENTE)

    def test_no_se_abre_chat_con_ficha_inactiva(self):
        Perfil.objects.filter(pk=self.ficha.pk).update(activo=False)
        Usuario.objects.filter(pk=self.marca.pk).update(celular_verificado=True)
        self.client.force_login(self.marca)
        self.assertEqual(self.client.post(f"/chat/iniciar/perfil/{self.ficha.pk}/").status_code, 404)
