"""Council de Mensajes (27-12-2026): fallos de lógica reproducidos y corregidos."""
from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from avisos import servicios as avisos_srv
from avisos.models import Aviso
from chat import servicios
from chat.models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta
from cuentas.models import Usuario
from directorio.models import Perfil, Verificacion
from directorio.verificacion import aprobar

FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ChatLogicaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.marca = Usuario.objects.create_user("955000271", "Marca Sol", rol="cliente", celular_verificado=True)
        self.taller = Usuario.objects.create_user("955000272", "Taller Luz", rol="taller", celular_verificado=True)
        self.ajeno = Usuario.objects.create_user("955000273", "Rosa Ajena", rol="cliente", celular_verificado=True)
        self.ficha = Perfil.objects.create(tipo="taller", nombre="Confecciones Luz", dueno=self.taller, da_servicio=True)
        self.conv, _, _ = servicios.obtener_o_crear_directa(self.taller, self.marca)
        self.url = reverse("chat:detalle", args=[self.conv.pk])
        self.client.force_login(self.marca)

    def _msg(self, autor, texto="Hola", conv=None):
        return Mensaje.objects.create(conversacion=conv or self.conv, autor=autor, texto=texto)

    def _leido(self, usuario):
        return Participante.objects.get(conversacion=self.conv, usuario=usuario).ultimo_leido

    def test_propuesta_nueva_no_pisa_la_aceptada(self):
        aprobar(Verificacion.objects.create(perfil=self.ficha))
        primera = servicios.proponer(self.conv, self.taller, que="300 polos")
        self.assertIsNone(servicios.responder(primera, self.marca, "aceptar"))
        servicios.proponer(self.conv, self.taller, que="otros 100")
        primera.refresh_from_db()
        self.assertEqual(primera.estado, Propuesta.Estado.ACEPTADA)

    def test_no_se_acepta_propuesta_de_cuenta_eliminada(self):
        prop = servicios.proponer(self.conv, self.taller, que="300 polos")
        Propuesta.objects.filter(pk=prop.pk).update(autor=None)
        self.assertIn("eliminó su cuenta", servicios.responder(prop, self.marca, "aceptar"))

    def test_bloquear_solo_a_quien_conversa_contigo(self):
        self.assertEqual(self.client.post(reverse("chat:bloquear", args=[self.ajeno.pk])).status_code, 404)
        self.assertFalse(Bloqueo.objects.exists())
        self.client.post(reverse("chat:bloquear", args=[self.taller.pk]))
        self.assertTrue(Bloqueo.objects.filter(bloqueador=self.marca, bloqueado=self.taller).exists())

    def test_aviso_vencido_no_abre_chat(self):
        aviso = avisos_srv.publicar(self.ajeno, tipo=Aviso.Tipo.TALLER, titulo="Busco taller", detalle="Jersey.")
        Aviso.objects.filter(pk=aviso.pk).update(vence=timezone.now() - timedelta(days=1))
        r = self.client.post(reverse("chat:iniciar_aviso", args=[aviso.pk]))
        self.assertRedirects(r, reverse("avisos:lista"), fetch_redirect_response=False)
        self.assertFalse(Conversacion.objects.filter(aviso=aviso).exists())

    def test_whatsapp_pide_celular_verificado(self):
        Participante.objects.filter(conversacion=self.conv).update(comparte_whatsapp=True)
        Usuario.objects.filter(pk=self.marca.pk).update(celular_verificado=False)
        r = self.client.get(reverse("chat:abrir_whatsapp", args=[self.conv.pk]))
        self.assertNotIn("wa.me", r.get("Location", ""))
        Participante.objects.filter(conversacion=self.conv).update(comparte_whatsapp=False)
        self.client.post(reverse("chat:compartir_whatsapp", args=[self.conv.pk]))
        self.assertFalse(Participante.objects.get(conversacion=self.conv, usuario=self.marca).comparte_whatsapp)

    def test_sondeo_no_ofrece_aceptar_sin_verificar_y_al_aprobar_se_activa(self):
        base = self._msg(self.taller)
        servicios.proponer(self.conv, self.taller, que="300 polos")
        d = self.client.get(self.url, {"desde": base.id}, **FETCH).json()
        self.assertNotIn('value="aceptar"', "".join(m["html"] for m in d["mensajes"]))
        self.assertIn("todavía no está verificado", d["verif_html"])
        ultimo = d["mensajes"][-1]["id"]
        aprobar(Verificacion.objects.create(perfil=self.ficha))
        d = self.client.get(self.url, {"desde": ultimo}, **FETCH).json()
        self.assertIn('value="aceptar"', d["mensajes"][0]["reemplazar"]["html"])
        self.assertNotIn("chat-verif", d["verif_html"])

    def test_franja_vuelve_a_la_conversacion(self):
        self.client.force_login(self.taller)
        servicios.proponer(self.conv, self.marca, que="300 polos")
        self.assertContains(self.client.get(self.url), f"?next={self.url}")

    def test_leido_hasta_lo_mostrado_y_sin_retroceder(self):
        m1 = self._msg(self.taller)
        self.client.get(self.url)
        self.assertEqual(self._leido(self.marca), m1.creado)
        m2 = self._msg(self.taller, "Otro")
        self.client.get(self.url, {"desde": m1.id}, **FETCH)  # pestaña oculta: llega pero no se vio
        self.assertEqual(servicios.sin_leer_total(self.marca), 1)
        self.client.get(self.url, {"desde": m2.id, "visible": "1"}, **FETCH)  # vuelve: ya no hay nada nuevo que traer
        self.assertEqual(servicios.sin_leer_total(self.marca), 0)
        servicios.marcar_leido(self.conv, self.marca, m1.creado)
        self.assertEqual(self._leido(self.marca), m2.creado)

    def test_solape_trae_el_que_se_confirmo_tarde(self):
        tarde, ultimo = self._msg(self.taller, "Tarde"), self._msg(self.taller, "Último")
        ids = lambda **q: [m["id"] for m in self.client.get(self.url, {"desde": ultimo.id, **q}, **FETCH).json()["mensajes"]]
        self.assertEqual(ids(), [])
        self.assertIn(tarde.id, ids(solape="1"))

    def test_desde_raro_no_da_error(self):
        for raro in ("²", "9" * 40, "abc"):
            self.assertEqual(self.client.get(self.url, {"desde": raro}).status_code, 200)

    def test_bandeja_no_crece_en_consultas_y_cuenta_bien(self):
        self._msg(self.taller); self._msg(self.taller, "Dos")
        url = reverse("chat:bandeja")
        self.client.get(url)
        with CaptureQueriesContext(connection, ) as una:
            r = self.client.get(url)
        self.assertEqual([c.sin_leer for c in r.context["conversaciones"]], [2])
        for i in range(8):
            otro = Usuario.objects.create_user(f"95500028{i}", f"Persona {i}", rol="cliente", celular_verificado=True)
            conv, _, _ = servicios.obtener_o_crear_directa(otro, self.marca)
            self._msg(otro, conv=conv)
        with CaptureQueriesContext(connection) as nueve:
            self.client.get(url)
        self.assertLessEqual(len(nueve) - len(una), 8 * 2)

    def test_conversacion_vacia_solo_la_ve_quien_la_abrio(self):
        self.assertFalse(servicios.conversaciones_de(self.marca).exists())
        self.assertTrue(servicios.conversaciones_de(self.taller).exists())

    def test_freno_de_mensajes(self):
        url = reverse("chat:enviar", args=[self.conv.pk])
        codigos = [self.client.post(url, {"texto": f"m{i}"}, **FETCH).status_code for i in range(31)]
        self.assertNotIn(429, codigos[:30])
        self.assertEqual(codigos[30], 429)

    def test_no_se_reporta_lo_propio(self):
        propio = self._msg(self.marca)
        self.assertEqual(self.client.post(reverse("chat:reportar", args=[propio.pk]), {"motivo": "spam"}).status_code, 404)
