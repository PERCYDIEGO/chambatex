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

    def test_mismo_celular_en_facebook_y_whatsapp_queda_el_contactado(self):
        """Pedidos 438 y 441: «corte» no contradice a «vestidos»."""
        kw = {"whatsapp": "987654321", "facebook": "", "cantidad": None}
        a, b = self.mk("a", 3, prendas="vestidos", **kw), self.mk("b", 2, prendas="corte", **kw)
        u = Usuario.objects.create_user("961000778", "T", password="Costura2026", rol="taller")
        PedidoContacto.objects.create(pedido=b, usuario=u)
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 1)
        a.refresh_from_db(); b.refresh_from_db()
        self.assertTrue(a.oculto)
        self.assertFalse(b.oculto)
        self.mk("c", 1, prendas="bordado", **kw)  # otro trabajo
        self.mk("d", 40, prendas="corte", **kw)  # otro día
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)
        self.mk("e", 1, prendas="corte", **{**kw, "whatsapp": "987654322"})
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)
        self.mk("g", 8, prendas="buzos", **{**kw, "whatsapp": "987654323"})
        self.mk("h", 3, prendas="corte, confección", **{**kw, "whatsapp": "987654323"})  # 329 y 453: horas después
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)
        self.mk("f", 0.5, prendas="confección", **kw)
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 1)

    def test_misma_foto_en_dos_grupos_queda_el_que_tiene_contacto(self):
        """Pedidos 469 y 471: mismo archivo de foto; uno traía el celular y el otro nada."""
        sin = self.mk("a", 5, facebook="", cantidad=None, foto="anuncios/a.webp")
        con = self.mk("b", 1, facebook="", cantidad=None, foto="anuncios/b.webp", whatsapp="987654321")
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 0)  # sin huellas no se nota
        self.assertEqual(PedidoVisto.ocultar_repetidos(huellas={"anuncios/a.webp": "x", "anuncios/b.webp": "x"}), 1)
        sin.refresh_from_db(); con.refresh_from_db()
        self.assertTrue(sin.oculto)
        self.assertFalse(con.oculto)

    def test_misma_foto_con_datos_distintos_no_se_oculta(self):
        huellas = {f"anuncios/{x}.webp": "x" for x in "abcd"} | {"anuncios/e.webp": "y"}
        self.mk("a", 6, whatsapp="987654321", facebook="", foto="anuncios/a.webp")
        self.mk("b", 5, whatsapp="987654322", facebook="", foto="anuncios/b.webp")  # otro cliente
        self.mk("c", 4, whatsapp="987654322", facebook="", foto="anuncios/c.webp", cantidad=300)  # otra cantidad
        self.mk("d", 3, facebook="", foto="anuncios/d.webp", prendas="buzos")  # otra prenda
        self.mk("e", 2.9, facebook="", foto="anuncios/e.webp", cantidad=None)  # otra foto
        self.assertEqual(PedidoVisto.ocultar_repetidos(huellas=huellas), 0)

    def test_la_carga_del_buzon_oculta_los_repetidos(self):
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from django.core.management import call_command
        self.mk("a", 3, foto="anuncios/a.webp", facebook="", cantidad=None)
        self.mk("b", 0.5, foto="anuncios/b.webp", facebook="", cantidad=None)
        base, salida = "sitio.management.commands.sincronizar_buzon.", StringIO()
        with patch(base + "configuracion", return_value=({}, "")), patch(base + "corregir_tipos", return_value={"leads": 0}), \
                patch(base + "sincronizar", return_value={"errores": 0}), patch(base + "exportar_acuses"), \
                patch(base + "avisar_si_hay_perdida"), patch(base + "completar_fotos", return_value=0), \
                patch(base + "guardar_originales", return_value=0), \
                TemporaryDirectory() as carpeta, \
                patch("directorio.management.commands.importar_hipertex.MINIATURAS", Path(carpeta)):
            for nombre in ("a.jpg", "b.png"):
                (Path(carpeta) / nombre).write_bytes(b"boxer")
            call_command("sincronizar_buzon", stdout=salida)
        self.assertIn('"repetidos": 1', salida.getvalue())

    def test_sin_contacto_se_agrupa_solo_si_es_del_mismo_rato(self):
        self.mk("a", 3, facebook="")
        self.mk("b", 2, facebook="")  # el mismo flyer en otro grupo, 1 h después
        self.mk("c", 0.1, facebook="")  # 3 h después: otro pedido
        self.assertEqual(PedidoVisto.ocultar_repetidos(), 1)
