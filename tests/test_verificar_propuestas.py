import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from telegram_bot import bot


class PropuestasVerificacionTests(SimpleTestCase):
    def test_ofrece_propuesta_en_un_toque_y_no_la_repite(self):
        propuesta = {"id": "abc123def456", "tel": "987654321", "solicitud": "hola", "capturado": "2026-12-28"}
        dato = {"encontrado": True, "id": 7, "nombre": "Ana", "rol": "", "celular": "9···321", "verificado": False}
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "propuestas.jsonl"
            archivo.write_text(json.dumps(propuesta) + "\n", encoding="utf-8")
            with patch.object(bot, "ESTADO", {}), patch.object(bot, "PROPUESTAS_VERIFICAR", str(archivo)), \
                    patch.object(bot, "guardar_estado"), patch.object(bot, "log"), \
                    patch.object(bot, "enviar") as enviar, \
                    patch.object(bot, "dato_verificacion", return_value=dato):
                bot.revisar_propuestas_verificar()
                bot.revisar_propuestas_verificar()
                enviar.assert_called_once()
                args = enviar.call_args.args
                self.assertEqual(args[0], bot.OWNER_ID)
                self.assertIn("Pedido de verificación", args[1])
                self.assertNotIn("987654321", args[1])
                teclado = args[2]["inline_keyboard"][0]
                self.assertEqual(teclado[0]["callback_data"], "va:ok:vabc123def4")
                self.assertEqual(teclado[1]["callback_data"], "va:no:vabc123def4")

    def test_cuenta_ya_verificada_no_propone(self):
        propuesta = {"id": "abc123def456", "tel": "987654321", "capturado": "2026-12-28"}
        dato = {"encontrado": True, "id": 7, "nombre": "Ana", "verificado": True}
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "propuestas.jsonl"
            archivo.write_text(json.dumps(propuesta) + "\n", encoding="utf-8")
            with patch.object(bot, "ESTADO", {}), patch.object(bot, "PROPUESTAS_VERIFICAR", str(archivo)), \
                    patch.object(bot, "guardar_estado"), patch.object(bot, "log"), \
                    patch.object(bot, "enviar") as enviar, \
                    patch.object(bot, "dato_verificacion", return_value=dato):
                bot.revisar_propuestas_verificar()
                enviar.assert_not_called()

    def test_boton_verificar_y_avisar_marca_y_manda_whatsapp(self):
        marcado = {"id": 7, "nombre": "Ana", "celular": "9···321", "verificado": True}
        estado = {"va_pendientes": {"vabc123def4": {"id": 7, "tel": "987654321", "nombre": "Ana"}}}
        cq = {"data": "va:ok:vabc123def4", "id": "q1",
              "message": {"chat": {"id": bot.OWNER_ID}, "message_id": 99}}
        with patch.object(bot, "ESTADO", estado), patch.object(bot, "guardar_estado"), \
                patch.object(bot, "responder"), patch.object(bot, "editar"), \
                patch.object(bot, "dato_verificacion", return_value=marcado) as nube, \
                patch.object(bot, "verificar_avisar_wa") as avisar:
            bot.manejar_callback(cq)
            nube.assert_called_once_with("marcar", "987654321", 7)
            avisar.assert_called_once_with(bot.OWNER_ID, "987654321", "Ana")
            self.assertEqual(estado["va_pendientes"], {})

    def test_boton_ignorar_no_marca_ni_avisa(self):
        estado = {"va_pendientes": {"vabc123def4": {"id": 7, "tel": "987654321", "nombre": "Ana"}}}
        cq = {"data": "va:no:vabc123def4", "id": "q2",
              "message": {"chat": {"id": bot.OWNER_ID}, "message_id": 99}}
        with patch.object(bot, "ESTADO", estado), patch.object(bot, "guardar_estado"), \
                patch.object(bot, "responder"), patch.object(bot, "editar"), \
                patch.object(bot, "dato_verificacion") as nube, \
                patch.object(bot, "verificar_avisar_wa") as avisar:
            bot.manejar_callback(cq)
            nube.assert_not_called()
            avisar.assert_not_called()
            self.assertEqual(estado["va_pendientes"], {})

    def test_sin_archivo_de_propuestas_no_falla(self):
        with patch.object(bot, "ESTADO", {}), \
                patch.object(bot, "PROPUESTAS_VERIFICAR", "D:\\no\\existe\\propuestas.jsonl"):
            bot.revisar_propuestas_verificar()
