import io
import json
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from cuentas.models import Usuario
from telegram_bot import bot


class VerificarCelularComandoTests(TestCase):
    def test_busca_y_marca_sin_mostrar_el_celular_completo(self):
        u = Usuario.objects.create_user("987654321", "Ana Prueba", celular_verificado=False)
        salida = io.StringIO()
        call_command("verificar_celular", "buscar", "+51 987 654 321", stdout=salida)
        dato = json.loads(salida.getvalue())
        self.assertEqual(dato["id"], u.pk)
        self.assertEqual(dato["celular"], "9···321")
        self.assertFalse(dato["verificado"])
        self.assertNotIn("987654321", salida.getvalue())

        salida = io.StringIO()
        call_command("verificar_celular", "marcar", "987654321", "--id", str(u.pk), stdout=salida)
        u.refresh_from_db()
        self.assertTrue(u.celular_verificado)
        self.assertTrue(json.loads(salida.getvalue())["verificado"])

    def test_no_marca_si_el_id_no_corresponde_al_celular(self):
        u = Usuario.objects.create_user("987654321", "Ana Prueba")
        with self.assertRaises(CommandError):
            call_command("verificar_celular", "marcar", "912345678", "--id", str(u.pk))


class VerificarTelegramTests(TestCase):
    def test_boton_pide_numero_y_confirmacion_marca_en_supabase(self):
        u = Usuario.objects.create_user("987654321", "Ana Prueba", celular_verificado=False)
        encontrado = json.dumps({
            "encontrado": True, "id": u.pk, "nombre": u.nombre, "rol": "cliente",
            "celular": "9···321", "verificado": False, "equipo": False,
        }, ensure_ascii=False)
        marcado = json.dumps({
            "id": u.pk, "nombre": u.nombre, "celular": "9···321", "verificado": True,
        }, ensure_ascii=False)
        with patch.object(bot, "ESTADO", {}), patch.object(bot, "OWNER_ID", 4321), \
                patch.object(bot, "guardar_estado"), patch.object(bot, "log"), \
                patch.object(bot, "enviar") as enviar, patch.object(bot, "editar") as editar, \
                patch.object(bot, "responder"), patch.object(bot, "verificar_avisar_wa") as avisar, \
                patch.object(bot, "manage_nube", side_effect=[encontrado, marcado]) as nube:
            bot.cmd_verificar(4321)
            self.assertEqual(bot.ESTADO.get("esperando"), "verificar")
            bot.manejar_texto(4321, {"text": "987654321"})
            self.assertEqual(bot.ESTADO["verificar"]["id"], u.pk)
            self.assertNotIn("987654321", str(enviar.call_args))
            bot.manejar_callback({
                "id": "q1", "data": "v:confirmar",
                "message": {"chat": {"id": 4321}, "message_id": 5},
            })
            self.assertEqual(nube.call_args_list[1].args[:3],
                             ("verificar_celular", "marcar", "987654321"))
            self.assertNotIn("987654321", str(editar.call_args))
            self.assertIn("Celular verificado", str(editar.call_args))
            avisar.assert_called_once_with(4321, "987654321", "Ana Prueba")

    def test_confirmar_manda_aviso_y_deshacer_no(self):
        marcado = json.dumps({"id": 7, "nombre": "Ana", "celular": "9···321", "verificado": True})
        quitado = json.dumps({"id": 7, "nombre": "Ana", "celular": "9···321", "verificado": False})
        with patch.object(bot, "ESTADO", {"verificar": {"id": 7, "celular": "987654321", "nombre": "Ana"}}), \
                patch.object(bot, "guardar_estado"), patch.object(bot, "log"), \
                patch.object(bot, "editar"), patch.object(bot, "verificar_avisar_wa") as avisar, \
                patch.object(bot, "manage_nube", side_effect=[marcado, quitado]):
            bot.manejar_verificacion(4321, 9, "confirmar")
            bot.manejar_verificacion(4321, 9, "deshacer")
            avisar.assert_called_once_with(4321, "987654321", "Ana")


class VerificarAvisoWhatsappTests(TestCase):
    def test_lanza_enviar_whatsapp_con_marca_texto_y_numero(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta)
            proceso = MagicMock()
            with patch.object(bot, "ESTADO", {}), patch.object(bot, "guardar_estado"), \
                    patch.object(bot, "log"), patch.object(bot, "ENVIOS_WA", str(ruta)), \
                    patch.object(bot, "VERIFICAR_WA_ACTIVO", True), \
                    patch.object(bot, "VERIFICAR_WA_MARCA", "Hipertex"), \
                    patch.object(bot, "VERIFICAR_WA_TEXTO", "Tu cuenta ya está verificada"), \
                    patch.object(bot.subprocess, "Popen", return_value=proceso) as popen, \
                    patch.object(bot.threading, "Thread") as hilo:
                bot.verificar_avisar_wa(4321, "+51 987 654 321", "Ana")
                trabajos = list(ruta.glob("verificar_*.json"))
                self.assertEqual(len(trabajos), 1)
                trabajo = json.loads(trabajos[0].read_text(encoding="utf-8"))
                self.assertEqual(trabajo["tel"], "987654321")
                self.assertEqual(trabajo["marca"], "Hipertex")
                self.assertIn("verificada", trabajo["texto"])
                args = popen.call_args.args[0]
                self.assertEqual(args[1], bot.ENVIAR_WA)
                self.assertEqual(args[2], str(trabajos[0]))
                hilo.assert_called_once()

    def test_no_envia_si_apagado_o_sin_numero_o_en_curso(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as carpeta:
            with patch.object(bot, "ESTADO", {"vw_enviando": __import__("time").time()}), \
                    patch.object(bot, "guardar_estado"), patch.object(bot, "log"), \
                    patch.object(bot, "ENVIOS_WA", carpeta), \
                    patch.object(bot, "VERIFICAR_WA_ACTIVO", True), \
                    patch.object(bot.subprocess, "Popen") as popen:
                bot.verificar_avisar_wa(4321, "987654321")
                popen.assert_not_called()
            with patch.object(bot, "ESTADO", {}), patch.object(bot, "guardar_estado"), \
                    patch.object(bot, "log"), patch.object(bot, "ENVIOS_WA", carpeta), \
                    patch.object(bot, "VERIFICAR_WA_ACTIVO", False), \
                    patch.object(bot.subprocess, "Popen") as popen:
                bot.verificar_avisar_wa(4321, "987654321")
                popen.assert_not_called()
            with patch.object(bot, "ESTADO", {}), patch.object(bot, "guardar_estado"), \
                    patch.object(bot, "log"), patch.object(bot, "ENVIOS_WA", carpeta), \
                    patch.object(bot, "VERIFICAR_WA_ACTIVO", True), \
                    patch.object(bot.subprocess, "Popen") as popen:
                bot.verificar_avisar_wa(4321, "no-es-celular")
                popen.assert_not_called()
