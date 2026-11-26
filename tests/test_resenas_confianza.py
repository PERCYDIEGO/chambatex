"""Percy 26-11-2026: que la nota sea confiable (reseñas verificadas, recordatorios y anti-fraude)."""
from datetime import timedelta
from decimal import Decimal
from urllib.parse import unquote

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from chat.models import Mensaje, Propuesta
from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario, hash_celular
from directorio.models import Perfil, Zona
from resenas import servicios as res_srv
from resenas.models import RecordatorioResena, Resena


class ConfianzaResenasTests(TestCase):
    def setUp(self):
        cache.clear()
        self.zona = Zona.objects.get(slug="gamarra")
        self.dueno = Usuario.objects.create_user("981000001", "Taller Uno", celular_verificado=True)
        self.cliente = Usuario.objects.create_user("981000002", "Cliente Uno", rol="cliente", celular_verificado=True)
        self.perfil = Perfil.objects.create(tipo="taller", nombre="Taller Uno", dueno=self.dueno,
                                            zona=self.zona, da_servicio=True)

    def _otro(self, cel, nombre):
        return Usuario.objects.create_user(cel, nombre, celular_verificado=True)

    def _resena(self, perfil, autor, puntos=5, trato=False):
        return Resena.objects.create(perfil=perfil, autor=autor, relacion="Les mandé a confeccionar",
                                     p1=puntos, p2=puntos, p3=puntos, p4=puntos,
                                     texto="Trabajamos juntos y cumplió con lo acordado.", con_trato=trato)

    def _trato(self, fecha=None):
        conv, _, _ = obtener_o_crear_directa(self.dueno, self.cliente, perfil=self.perfil)
        return Propuesta.objects.create(
            conversacion=conv, autor=self.dueno, que="300 polos", estado=Propuesta.Estado.ACEPTADA,
            respondida_por=self.cliente, respondida=timezone.now(),
            fecha_entrega=fecha or timezone.localdate() - timedelta(days=2))

    def test_sello_exige_tres_resenas_con_trato_y_estas_pesan_el_doble(self):
        for i in range(3):
            self._resena(self.perfil, self._otro(f"9810001{i:02d}", f"U{i}"), trato=True)
        res_srv.recalcular(self.perfil.pk)
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.num_verificadas, 3)
        self.assertEqual(self.perfil.promedio_verificado, Decimal("5.00"))
        self.assertTrue(self.perfil.muy_recomendado)

        sin_trato = Perfil.objects.create(tipo="taller", nombre="Sin trato", dueno=self._otro("981000199", "Otro"),
                                          zona=self.zona, da_servicio=True)
        for i in range(3):
            self._resena(sin_trato, self._otro(f"9810002{i:02d}", f"V{i}"))
        res_srv.recalcular(sin_trato.pk)
        sin_trato.refresh_from_db()
        self.assertFalse(sin_trato.muy_recomendado)
        self.assertGreater(self.perfil.puntaje_orden, sin_trato.puntaje_orden)

    def test_trato_cerrado_programa_recordatorio_y_envia_maximo_dos(self):
        prop = self._trato()
        rec = res_srv.programar_recordatorio(prop)
        self.assertIsNotNone(rec)
        self.assertEqual(rec.perfil, self.perfil)
        self.assertEqual(rec.destinatario, self.cliente)

        self.assertEqual(res_srv.enviar_recordatorios(), 1)
        rec.refresh_from_db()
        self.assertEqual(rec.enviados, 1)
        url = settings.SITIO_URL.rstrip("/") + reverse("resenas:escribir", args=["talleres", self.perfil.slug])
        self.assertTrue(Mensaje.objects.filter(tipo=Mensaje.Tipo.SISTEMA, texto__contains=url).exists())
        self.client.force_login(self.cliente)
        html = self.client.get(reverse("chat:detalle", args=[rec.propuesta.conversacion_id])).content.decode()
        self.assertIn(f'<a href="{url}"', html)

        self.assertEqual(res_srv.enviar_recordatorios(ahora=rec.programado_para + timedelta(seconds=1)), 1)
        rec.refresh_from_db()
        self.assertEqual(rec.enviados, 2)
        self.assertFalse(rec.activo)
        self.assertEqual(res_srv.enviar_recordatorios(ahora=timezone.now() + timedelta(days=30)), 0)

    def test_al_resenar_se_apaga_el_recordatorio_y_el_aviso_de_la_cabecera(self):
        rec = res_srv.programar_recordatorio(self._trato())
        self.assertEqual(res_srv.pendientes_de(self.cliente), 1)
        res_srv.guardar(self.perfil, self.cliente, "Les mandé a confeccionar", [5, 5, 5, 5],
                        "Nos entregaron los polos en fecha y el acabado estuvo bien.")
        rec.refresh_from_db()
        self.assertFalse(rec.activo)
        self.assertEqual(res_srv.pendientes_de(self.cliente), 0)
        resena = Resena.objects.get(autor=self.cliente)
        self.assertTrue(resena.con_trato)
        self.assertEqual(resena.propuesta_id, rec.propuesta_id)

    def test_mismo_dispositivo_y_celular_no_pueden_inflar_la_nota(self):
        u2 = self._otro("981000301", "Cuenta dos")
        self._resena(self.perfil, u2)
        self.assertIn("Otra cuenta de este dispositivo", res_srv.puede_resenar(self.cliente, self.perfil, [u2.id]))
        self.assertIsNone(res_srv.puede_resenar(self.cliente, self.perfil, [self.cliente.id]))

        u3 = self._otro("981000302", "Cuenta tres")
        otro_perfil = Perfil.objects.create(tipo="taller", nombre="Otro taller", dueno=self._otro("981000303", "Dueño dos"),
                                            zona=self.zona, da_servicio=True)
        self._resena(otro_perfil, u3)
        recien = self._otro("981000304", "Cuenta reciente")
        tercero = Perfil.objects.create(tipo="taller", nombre="Tercer taller", dueno=self._otro("981000305", "Dueño tres"),
                                        zona=self.zona, da_servicio=True)
        self.assertIn("cuenta es reciente", res_srv.puede_resenar(recien, tercero, [u2.id, u3.id]))

        propia = Perfil.objects.create(tipo="taller", nombre="Taller propio", origen="importado",
                                       zona=self.zona, celular_huella=hash_celular(self.cliente.celular))
        self.assertIn("parece tuya", res_srv.puede_resenar(self.cliente, propia))

    def test_mis_tratos_lleva_boton_y_precarga_la_relacion(self):
        res_srv.programar_recordatorio(self._trato())
        self.client.force_login(self.cliente)
        html = self.client.get(reverse("chat:tratos")).content.decode()
        self.assertIn("Calificar y reseñar", html)
        self.assertIn("Esperando tu reseña", html)
        self.assertIn("relacion=Les", html)
        self.assertNotIn("Cierra el círculo", html)

        url = reverse("resenas:escribir", args=["talleres", self.perfil.slug])
        r = self.client.get(url, {"relacion": "Les mandé a confeccionar"})
        self.assertEqual(r.context["form"].initial["relacion"], "Les mandé a confeccionar")
        self.assertIn("esperando tu reseña", self.client.get("/avisos/").content.decode())

    def test_recordatorio_por_whatsapp_lleva_el_enlace_de_la_resena(self):
        rec = res_srv.programar_recordatorio(self._trato())
        conv = rec.propuesta.conversacion
        self.client.force_login(self.cliente)
        self.client.post(reverse("chat:compartir_whatsapp", args=[conv.pk]))
        self.client.force_login(self.dueno)
        self.client.post(reverse("chat:compartir_whatsapp", args=[conv.pk]))
        self.client.force_login(self.cliente)
        r = self.client.get(reverse("chat:abrir_whatsapp", args=[conv.pk]) + f"?recordatorio={rec.pk}")
        self.assertTrue(r["Location"].startswith("https://wa.me/51"))
        location = unquote(r["Location"])
        self.assertIn("Aquí va mi reseña de Taller Uno", location)
        self.assertNotIn("¿Me dejas tu reseña", location)
        self.assertIn("resena", location)
        self.assertNotIn(self.dueno.celular, r.content.decode())

    def test_banner_no_aparece_antes_de_la_entrega(self):
        res_srv.programar_recordatorio(self._trato(fecha=timezone.localdate() + timedelta(days=3)))
        self.assertEqual(res_srv.pendientes_de(self.cliente), 0)
        self.client.force_login(self.cliente)
        self.assertNotIn("esperando tu reseña", self.client.get("/avisos/").content.decode())

    def test_propuesta_del_cliente_no_hace_resenar_la_ficha_del_taller(self):
        conv, _, _ = obtener_o_crear_directa(self.dueno, self.cliente, perfil=self.perfil)
        prop = Propuesta.objects.create(
            conversacion=conv, autor=self.cliente, que="Confecciona 100 polos", estado=Propuesta.Estado.ACEPTADA,
            respondida_por=self.dueno, respondida=timezone.now(), fecha_entrega=timezone.localdate() + timedelta(days=2))
        self.assertIsNone(res_srv.programar_recordatorio(prop))

    def test_ficha_con_sello_muestra_la_nota_verificada(self):
        for i in range(3):
            self._resena(self.perfil, self._otro(f"9810004{i:02d}", f"V{i}"), trato=True)
        self._resena(self.perfil, self._otro("981000410", "Sin trato"), puntos=1)
        res_srv.recalcular(self.perfil.pk)
        html = self.client.get(self.perfil.get_absolute_url()).content.decode()
        self.assertIn("Muy recomendado", html)
        self.assertIn("Nota de 5.0 sobre 5 en tratos verificados", html)
        self.assertIn("con trato", html)
