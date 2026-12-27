"""La publicidad usa solo la sesión del monitor y nunca publica sin ser la página. Sin red ni navegador."""
import os
import unittest
from unittest import mock

import facebook_bot
import lanzar_publicidad

MONITOR = {"MONITOR_FB_PROFILE": "X:/perfil", "MONITOR_FB_CDP": "9999", "MONITOR_FB_ACTOR_ID": "123",
           "MONITOR_WA_PROFILE": "X:/wa", "MONITOR_WA_CDP": "9998"}


class Contexto:
    def __init__(self, i_user):
        self.i_user = i_user

    def cookies(self, _url):
        return [{"name": "i_user", "value": self.i_user}] if self.i_user else []


class SesionMonitor(unittest.TestCase):
    def test_pasa_la_sesion_de_las_dos_redes(self):
        with mock.patch.dict(os.environ, MONITOR, clear=True):
            lanzar_publicidad.usar_sesion_monitor(["facebook", "whatsapp"])
            for nombre, valor in MONITOR.items():
                self.assertEqual(os.environ[nombre.replace("MONITOR", "CHAMBATEX")], valor)

    def test_sin_monitor_se_detiene_y_descarta_lo_heredado(self):
        for red in ("facebook", "whatsapp"):
            with mock.patch.dict(os.environ, {"CHAMBATEX_FB_PROFILE": "otro", "CHAMBATEX_WA_PROFILE": "otro"}, clear=True):
                with self.assertRaises(RuntimeError):
                    lanzar_publicidad.usar_sesion_monitor([red])
                self.assertNotIn(f"CHAMBATEX_{'FB' if red == 'facebook' else 'WA'}_PROFILE", os.environ)

    def _asegurar(self, esperado, i_user):
        bot = facebook_bot.BotFacebook()
        bot._ctx, bot.page = Contexto(i_user), mock.MagicMock()
        bot.page.locator.return_value.locator.return_value.first.is_visible.return_value = False
        reloj = iter(range(0, 1000, 6))
        with mock.patch.dict(os.environ, {"CHAMBATEX_FB_ACTOR_ID": esperado}), \
                mock.patch.object(facebook_bot.time, "monotonic", lambda: next(reloj)), \
                mock.patch.object(facebook_bot.time, "sleep"):
            return bot._asegurar_actor()

    def test_candado_de_pagina(self):
        self.assertTrue(self._asegurar("123", "123"))
        self.assertFalse(self._asegurar("123", ""))     # perfil personal
        self.assertFalse(self._asegurar("123", "456"))  # otra página
        self.assertFalse(self._asegurar("", "123"))     # sin página declarada


if __name__ == "__main__":
    unittest.main()
