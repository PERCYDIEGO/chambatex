from io import BytesIO, StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from avisos.models import Pago, Plan
from cuentas.models import Usuario
from sitio.models import Actualizacion, Configuracion


def imagen():
    buf = BytesIO()
    Image.new("RGB", (40, 40), "red").save(buf, "PNG")
    return SimpleUploadedFile("captura.png", buf.getvalue(), content_type="image/png")


class AlertasTelegramTests(TestCase):
    def test_cuenta_nueva_avisa_sin_celular(self):
        with patch("sitio.notificaciones.avisar_telegram", return_value=True) as avisar:
            with self.captureOnCommitCallbacks(execute=True):
                usuario = Usuario.objects.create_user("987654321", "Ana", rol="taller")
        self.assertEqual(avisar.call_count, 1)
        mensaje = avisar.call_args.args[0]
        self.assertIn("Cuenta nueva en ChambaTex", mensaje)
        self.assertEqual(avisar.call_args.kwargs.get("boton", ("", ""))[0], "Abrir en el panel")
        self.assertIn(f"/cuentas/usuario/{usuario.pk}/change/", mensaje)
        self.assertNotIn(usuario.celular, mensaje)

    def test_pago_nuevo_avisa_una_sola_vez(self):
        with patch("sitio.notificaciones.avisar_telegram", return_value=True) as avisar:
            with self.captureOnCommitCallbacks(execute=True):
                usuario = Usuario.objects.create_user("987654322", "Ana", celular_verificado=True)
                plan = Plan.objects.create(codigo="paquete20", nombre="20 avisos", precio=10,
                                           avisos=20, dias=30, beneficios="Publica")
                pago = Pago.objects.create(usuario=usuario, plan=plan, monto=10, captura=imagen())
                pago.nota = "revisado"
                pago.save(update_fields=["nota"])
        mensajes = [llamada.args[0] for llamada in avisar.call_args_list]
        de_pago = [m for m in mensajes if "Nuevo pago por revisar" in m]
        self.assertEqual(len(de_pago), 1)
        self.assertIn(f"/avisos/pago/{pago.pk}/change/", de_pago[0])
        self.assertIn("S/ 10.00", de_pago[0])
        self.assertNotIn(usuario.celular, de_pago[0])


class PagarSinDatosDeCobroTests(TestCase):
    def setUp(self):
        cache.clear()
        self.usuario = Usuario.objects.create_user("987654323", "Ana", celular_verificado=True)
        self.plan = Plan.objects.create(codigo="paquete20b", nombre="20 avisos", precio=10,
                                        avisos=20, dias=30, beneficios="Publica")
        self.client.force_login(self.usuario)
        self.url = reverse("avisos:pagar", args=[self.plan.codigo])
        parche = patch("resenas.servicios.pendientes_de", create=True, return_value=0)
        parche.start()
        self.addCleanup(parche.stop)

    def test_sin_numero_ni_qr_no_envia_a_pagar(self):
        conf = Configuracion.actual()
        conf.yape_numero = ""
        conf.plin_numero = ""
        conf.yape_qr = None
        conf.save()
        with patch("sitio.context._qr_repo", return_value=False):
            respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "No envíes dinero todavía")
        self.assertNotContains(respuesta, "Enviar captura")

    def test_con_numero_muestra_formulario(self):
        conf = Configuracion.actual()
        conf.yape_numero = "987654321"
        conf.pago_titular = "Percy D"
        conf.save()
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Enviar captura")
        self.assertContains(respuesta, "Percy D")
        self.assertContains(respuesta, "Revisamos el pago")
        self.assertContains(respuesta, "Cópialo de la captura")

    def test_qr_del_repo_se_usa_si_existe(self):
        conf = Configuracion.actual()
        conf.yape_numero = "987654321"
        conf.save()
        with patch("sitio.context._qr_repo", return_value=True):
            respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "/static/qr/yape.jpg?v=")

    def test_sin_qr_repo_sigue_usando_el_admin(self):
        conf = Configuracion.actual()
        conf.yape_numero = "987654321"
        conf.save()
        with patch("sitio.context._qr_repo", return_value=False):
            respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, "/static/qr/yape.jpg")
        self.assertContains(respuesta, "Enviar captura")


class AlertasActualizacionTests(TestCase):
    def test_turno_avisa_el_inicio(self):
        with patch("sitio.management.commands.actualizacion.avisar_telegram", return_value=True) as avisar:
            with self.assertRaises(SystemExit):
                call_command("actualizacion", "turno", "--cada-horas", "3")
        mensaje = avisar.call_args.args[0]
        self.assertIn("iniciada · 0%", mensaje)
        self.assertIn("Preparando la PC", mensaje)

    def test_progreso_avisa_solo_al_cruzar_un_hito(self):
        act = Actualizacion.objects.create(
            origen=Actualizacion.Origen.BOTON, estado=Actualizacion.Estado.CORRIENDO,
            inicio=timezone.now(), progreso=0)
        with patch("sitio.management.commands.actualizacion.avisar_telegram", return_value=True) as avisar:
            for porcentaje in (10, 12, 50, 50):
                call_command("actualizacion", "progreso", "--id", str(act.pk),
                             "--porcentaje", str(porcentaje), "--etapa", "Subiendo fichas")
        mensajes = [llamada.args[0] for llamada in avisar.call_args_list]
        self.assertEqual(len(mensajes), 2)
        self.assertIn("10%", mensajes[0])
        self.assertIn("50%", mensajes[1])
        self.assertIn("Subiendo fichas", mensajes[1])

    def test_terminar_avisa_el_resultado(self):
        act = Actualizacion.objects.create(
            origen=Actualizacion.Origen.BOTON, estado=Actualizacion.Estado.CORRIENDO,
            inicio=timezone.now(), progreso=90)
        with patch("sitio.management.commands.actualizacion.avisar_telegram", return_value=True) as avisar:
            call_command("actualizacion", "terminar", "--id", str(act.pk), "--estado", "ok")
        mensaje = avisar.call_args.args[0]
        self.assertIn("✅ Actualización lista", mensaje)
        self.assertIn(f"#{act.pk}", mensaje)

    def test_pedir_y_consultar_para_el_bot(self):
        pedido = StringIO()
        call_command("actualizacion", "pedir", stdout=pedido)
        pk = pedido.getvalue().strip().split("|")[0]
        self.assertTrue(pk.isdigit())
        self.assertIn("|nueva", pedido.getvalue())

        repedido = StringIO()
        call_command("actualizacion", "pedir", stdout=repedido)
        self.assertEqual(repedido.getvalue().strip(), f"{pk}|existente")

        consulta = StringIO()
        call_command("actualizacion", "consultar", stdout=consulta)
        self.assertIn(f"{pk}|pedida|0|", consulta.getvalue())

    def test_ultima_fecha_para_el_bot(self):
        Actualizacion.objects.create(estado=Actualizacion.Estado.ERROR, fin=timezone.now())
        fin = timezone.now().replace(minute=15, second=0, microsecond=0)
        Actualizacion.objects.create(estado=Actualizacion.Estado.OK, fin=fin, resumen="Fichas: 3 nuevas")
        salida = StringIO()
        call_command("actualizacion", "ultima", stdout=salida)
        texto = salida.getvalue().strip()
        self.assertTrue(texto.startswith(f"{timezone.localtime(fin):%d/%m/%Y %H:%M}"))
        self.assertIn("Fichas: 3 nuevas", texto)

    def test_ultima_sin_cargas_correctas(self):
        salida = StringIO()
        call_command("actualizacion", "ultima", stdout=salida)
        self.assertEqual(salida.getvalue().strip(), "NADA")


class BotonTelegramTests(TestCase):
    """Percy 14-12-2026: el botón al panel solo va con https (Telegram rechaza 127.0.0.1 y se perdería el aviso)."""

    def _enviado(self, boton):
        import json
        from unittest.mock import MagicMock
        from django.test import override_settings
        from sitio import notificaciones
        resp = MagicMock(status=200)
        resp.__enter__.return_value = resp
        with override_settings(TELEGRAM_TOKEN="t", TELEGRAM_CHAT_ID="1"), \
                patch("sitio.notificaciones.urllib.request.urlopen", return_value=resp) as uo:
            notificaciones.avisar_telegram("hola", boton=boton, html=True)
        return json.loads(uo.call_args.args[0].data)

    def test_boton_https_se_pone(self):
        cuerpo = self._enviado(("Abrir", "https://chambatex.pe/admin/x/"))
        self.assertEqual(cuerpo["reply_markup"]["inline_keyboard"][0][0]["url"], "https://chambatex.pe/admin/x/")
        self.assertEqual(cuerpo["parse_mode"], "HTML")

    def test_boton_local_no_se_pone(self):
        self.assertNotIn("reply_markup", self._enviado(("Abrir", "http://127.0.0.1:8100/admin/x/")))
