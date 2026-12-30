"""Reintentos y latidos del bot con Telegram simulado."""
from unittest.mock import call, patch

from django.test import SimpleTestCase

from telegram_bot import bot


class FinDelBucle(BaseException):
    """Detiene main aunque el bucle capture Exception."""


class BotAutorecuperacionTests(SimpleTestCase):
    def setUp(self):
        for objeto, nombre, opciones in (
            (bot, "TOKEN", {"new": "simulado"}),
            (bot, "tomar_candado", {"return_value": object()}),
            (bot, "log", {}),
            (bot, "escribir_latido", {}),
            (bot.time, "sleep", {}),
        ):
            parche = patch.object(objeto, nombre, **opciones)
            parche.start()
            self.addCleanup(parche.stop)

    def test_reintenta_get_me_hasta_llegar_a_get_updates(self):
        respuestas = [None, None, {"username": "simulado"}, True, FinDelBucle]
        with patch.object(bot, "tg", side_effect=respuestas) as telegram:
            with self.assertRaises(FinDelBucle):
                bot.main()

        self.assertEqual(telegram.call_args_list[:3], [call("getMe", timeout=20)] * 3)
        self.assertEqual(
            [pedido.args[0] for pedido in telegram.call_args_list[3:]],
            ["setMyCommands", "getUpdates"],
        )
        self.assertEqual(bot.escribir_latido.call_args_list, [call("sin_red", 1), call("sin_red", 2)])
        self.assertEqual(bot.time.sleep.call_args_list, [call(1), call(2)])
        self.assertEqual(bot.log.call_count, 3)
        bot.log.assert_any_call("iniciado @simulado")
        bot.log.assert_any_call("Telegram reconectado")

    def test_get_updates_recupera_el_latido_y_limita_la_espera(self):
        fallos = 21
        respuestas = [{"username": "simulado"}, True, *([None] * fallos), [], FinDelBucle]
        with patch.object(bot, "tg", side_effect=respuestas):
            with self.assertRaises(FinDelBucle):
                bot.main()

        self.assertEqual(
            bot.escribir_latido.call_args_list,
            [call("sin_red", errores) for errores in range(1, fallos + 1)] + [call("ok")],
        )
        esperas = [pausa.args[0] for pausa in bot.time.sleep.call_args_list]
        self.assertEqual(len(esperas), fallos)
        self.assertLess(esperas[0], esperas[-1])
        self.assertLessEqual(max(esperas), 30)
        self.assertEqual(bot.log.call_count, 4)
        bot.log.assert_called_with("Telegram reconectado")

    def test_abrir_telegram_prefiere_ipv4_y_hace_respaldo(self):
        pedido = object()
        with patch.object(bot, "ABRIDOR_IPV4") as ipv4, patch.object(bot.urllib.request, "urlopen") as comun:
            bot.abrir_telegram(pedido, timeout=15)
            ipv4.open.assert_called_once_with(pedido, timeout=15)
            comun.assert_not_called()

        with patch.object(bot, "ABRIDOR_IPV4") as ipv4, patch.object(bot.urllib.request, "urlopen") as comun:
            ipv4.open.side_effect = OSError("sin IPv4")
            bot.abrir_telegram(pedido, timeout=15)
            comun.assert_called_once_with(pedido, timeout=15)
