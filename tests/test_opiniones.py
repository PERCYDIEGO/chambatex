"""Opinión personalizada de usuarios registrados (Percy 03-12-2026)."""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from cuentas.models import Usuario
from opiniones.models import Opinion


class OpinionesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = Usuario.objects.create_user("955000391", "Rosa Quispe", rol="maquinista", celular_verificado=True)
        Usuario.objects.filter(pk=self.u.pk).update(creado=timezone.now() - timedelta(days=8))
        self.client.force_login(self.u)

    def test_tarjeta_personalizada_por_nombre_y_rol(self):
        # council UX 09-12-2026: solo en Para ti (en Inicio tapaba el buscador)
        self.assertNotIn('class="opinion"', self.client.get("/").content.decode())
        # council 14-12-2026: quien aún no dijo su oficio ve primero esa pregunta; la encuesta va al final de la página
        self.assertNotIn('class="opinion"', self.client.get("/para-ti/").content.decode())
        from directorio.models import Especialidad
        self.client.post("/para-ti/lo-mio/", {"op": Especialidad.objects.get(slug="remalladora").pk})
        html = self.client.get("/para-ti/").content.decode()
        self.assertIn("Hola Rosa, ¿ya encontraste chamba con ChambaTex?", html)
        self.assertIn('value="todavia"', html)
        self.assertGreater(html.index('class="opinion"'), html.rindex('class="item novedades"'))

    def test_recien_registrado_no_la_ve(self):
        Usuario.objects.filter(pk=self.u.pk).update(creado=timezone.now())
        self.assertNotIn('class="opinion"', self.client.get("/para-ti/").content.decode())

    def test_si_avisa_y_no_vuelve_a_salir_en_30_dias(self):
        with mock.patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            r = self.client.post("/opinion/", {"respuesta": "si", "volver": "/avisos/"})
        self.assertRedirects(r, "/avisos/", fetch_redirect_response=False)
        self.assertIn("ya encontraste chamba", tg.call_args[0][0])
        self.assertNotIn("955000391", tg.call_args[0][0])  # sin celular
        self.client.logout(); self.client.force_login(self.u)
        self.assertNotIn('class="opinion"', self.client.get("/").content.decode())

    def test_todavia_pide_comentario(self):
        r = self.client.post("/opinion/", {"respuesta": "todavia", "volver": "/"})
        op = Opinion.objects.get()
        self.assertTrue(r.url.startswith(f"/opinion/{op.pk}/"))
        with mock.patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/opinion/{op.pk}/", {"comentario": "No hay talleres en Comas", "volver": "/"})
        op.refresh_from_db()
        self.assertEqual(op.comentario, "No hay talleres en Comas")
        self.assertIn("No hay talleres en Comas", tg.call_args[0][0])

    def test_cerrar_no_avisa_y_espera(self):
        with mock.patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            self.client.post("/opinion/", {"respuesta": "cerrado"})
        tg.assert_not_called()
        self.assertEqual(Opinion.objects.get().respuesta, "cerrado")

    def test_otro_no_ve_ni_comenta_opinion_ajena_y_volver_externo(self):
        op = Opinion.objects.create(usuario=self.u, respuesta="todavia")
        otro = Usuario.objects.create_user("955000392", "Otro", rol="taller", celular_verificado=True)
        self.client.force_login(otro)
        self.assertEqual(self.client.get(f"/opinion/{op.pk}/").status_code, 404)
        r = self.client.post("/opinion/", {"respuesta": "si", "volver": "https://malo.com/"})
        self.assertEqual(r.url, "/")
