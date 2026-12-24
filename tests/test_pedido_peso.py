"""Percy 14-12-2026: el cupo semanal de clientes pesa distinto: WhatsApp 1, Messenger o comentario ½."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos import servicios
from avisos.models import PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Perfil


class PesoCupoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = Usuario.objects.create_user("961000888", "Taller Peso", password="Costura2026", rol="taller",
                                             celular_verificado=True)
        Perfil.objects.create(tipo="taller", nombre="Taller Peso", dueno=self.u, descripcion="Confecciono polos")
        hace = timezone.now() - timedelta(hours=2)
        fb = "https://www.facebook.com/profile.php?id=1000123456789"
        self.msg = [PedidoVisto.objects.create(ref=f"m{i}", prendas="polos", publicado=hace, facebook=fb) for i in range(3)]
        self.wa = PedidoVisto.objects.create(ref="w1", prendas="polos", publicado=hace, whatsapp="987654321")
        self.client.force_login(self.u)
        self.tope = servicios.pedidos_gratis_semana()  # 1 o 3 según el lanzamiento

    def restantes(self):
        return servicios.acceso_pedidos(self.u).restantes

    def test_pesos_por_tipo(self):
        self.assertEqual(self.wa.peso_cupo, 2)
        self.assertEqual(self.msg[0].peso_cupo, 1)

    def test_messenger_gasta_medio_y_whatsapp_uno(self):
        self.client.post(f"/contactar/pedido-messenger/{self.msg[0].pk}/")
        self.assertEqual(PedidoContacto.objects.get(usuario=self.u).peso, 1)
        self.assertEqual(servicios.acceso_pedidos(self.u).medios, self.tope * 2 - 1)

    def test_dos_messenger_cuestan_un_whatsapp(self):
        for p in self.msg[:2]:
            self.client.post(f"/contactar/pedido-messenger/{p.pk}/")
        self.assertEqual(servicios.acceso_pedidos(self.u).medios, self.tope * 2 - 2)

    def test_whatsapp_pesa_uno_y_guarda_peso_2(self):
        self.client.post(f"/contactar/pedido/{self.wa.pk}/")
        self.assertEqual(PedidoContacto.objects.get(usuario=self.u).peso, 2)
        self.assertEqual(servicios.acceso_pedidos(self.u).medios, self.tope * 2 - 2)

    def test_con_medio_cupo_no_alcanza_para_whatsapp(self):
        # deja exactamente ½ cliente
        for i in range(self.tope * 2 - 1):
            PedidoContacto.objects.create(pedido=PedidoVisto.objects.create(ref=f"x{i}", prendas="polos",
                                          publicado=timezone.now(), facebook="https://www.facebook.com/profile.php?id=1"),
                                          usuario=self.u, peso=1)
        a = servicios.acceso_pedidos(self.u)
        self.assertTrue(a.puede)
        self.assertEqual(str(a.restantes), "½")
        self.client.post(f"/contactar/pedido/{self.wa.pk}/")
        self.assertFalse(PedidoContacto.objects.filter(pedido=self.wa).exists())
        self.client.post(f"/contactar/pedido-messenger/{self.msg[0].pk}/")  # ½ sí alcanza para Messenger
        self.assertTrue(PedidoContacto.objects.filter(pedido=self.msg[0]).exists())
        self.assertFalse(servicios.acceso_pedidos(self.u).puede)

    def test_contactos_anteriores_pesan_uno(self):
        c = PedidoContacto.objects.create(pedido=self.wa, usuario=self.u)
        self.assertEqual(c.peso, 2)

    def test_texto_de_cupo(self):
        self.assertEqual(str(servicios._cupo_texto(3)), "1½")
        self.assertEqual(str(servicios._cupo_texto(1)), "½")
        self.assertEqual(servicios._cupo_texto(4), 2)

    def test_pagina_dice_cuanto_cuesta(self):
        self.assertContains(self.client.get(f"/avisos/pedido/{self.msg[0].pk}/"), "Gasta medio cliente")
        self.assertContains(self.client.get(f"/avisos/pedido/{self.wa.pk}/"), "Gasta 1 de tus clientes")


class NovedadesPesoTests(TestCase):
    def test_nota_cupo_singular_con_medio(self):
        from sitio.novedades import _nota_cupo
        a = servicios.AccesoPedidos(True, "", servicios._cupo_texto(1), 1, None, False, None, 1)
        self.assertIn("Te queda ½ cliente esta semana", _nota_cupo(a))
        a = servicios.AccesoPedidos(True, "", servicios._cupo_texto(3), 3, None, False, None, 3)
        self.assertIn("Te quedan 1½ clientes", _nota_cupo(a))

    def test_oferta_sin_medios_sigue_diciendo_clientes(self):
        a = servicios.AccesoPedidos(True, "", 2, None, None, True)
        self.assertEqual(a.queda_txt, "Te quedan 2 clientes")


class RepetidosTests(TestCase):
    def mk(self, ref, horas, **kw):
        base = {"prendas": "polos", "cantidad": 800, "facebook": "https://www.facebook.com/profile.php?id=1000123456789",
                "publicado": timezone.now() - timedelta(hours=horas)}
        base.update(kw)
        return PedidoVisto.objects.create(ref=ref, **base)

    def test_mismo_cliente_en_dos_grupos_queda_uno(self):
        a, b = self.mk("a", 3), self.mk("b", 2)
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 1)
        a.refresh_from_db(); b.refresh_from_db()
        self.assertFalse(a.oculto)
        self.assertTrue(b.oculto)

    def test_distinta_cantidad_o_dia_distinto_no_se_oculta(self):
        self.mk("a", 3)
        self.mk("b", 2, cantidad=500)
        self.mk("c", 40)  # otro día: nadie lo marca repetido
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)

    def test_si_ya_lo_contactaron_no_se_oculta(self):
        self.mk("a", 3)
        b = self.mk("b", 2)
        u = Usuario.objects.create_user("961000777", "T", password="Costura2026", rol="taller")
        PedidoContacto.objects.create(pedido=b, usuario=u)
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)

    def test_sin_contacto_se_agrupa_solo_si_es_del_mismo_rato(self):
        self.mk("a", 3, facebook="")
        self.mk("b", 2, facebook="")  # el mismo flyer en otro grupo, 1 h después
        self.mk("c", 0.1, facebook="")  # 3 h después: otro pedido
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 1)
