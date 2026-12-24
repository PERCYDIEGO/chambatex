import json

from django.test import TestCase

from cuentas.models import Usuario
from telegram_bot.bot import _activos, cmd_activos


class ActivosFallbackTests(TestCase):
    databases = ("default",)
    def test_nube_sin_resultados_caer_a_local(self):
        from telegram_bot import bot

        original = bot.manage_nube
        bot.manage_nube = lambda *args: '{"usuarios": []}'
        try:
            filas, origen = _activos(3)
        finally:
            bot.manage_nube = original
        self.assertEqual(origen, "BD local")
        self.assertEqual(filas, [])

    def test_nube_con_resultados_se_usa_sin_cambiar(self):
        from telegram_bot import bot

        original = bot.manage_nube
        bot.manage_nube = lambda *args: '{"usuarios": [{"id": 7, "nombre": "Ana", "rol": "cliente", "vistas": 4, "para_ti": "14/12 10:00"}]}'
        try:
            filas, origen = _activos(3)
        finally:
            bot.manage_nube = original
        self.assertEqual(origen, "Producción")
        self.assertEqual(filas[0]["id"], 7)


class ActivosComandoTests(TestCase):
    databases = ("default",)
    def test_cmd_activos_envia_la_lista_y_el_boton(self):
        from telegram_bot import bot

        enviados = []
        original_enviar = bot.enviar
        original_filas = bot.filas_activas
        original_nube = bot.manage_nube
        bot.enviar = lambda chat, texto, teclado=None, html=False: enviados.append((texto, teclado, html))
        bot.filas_activas = lambda limite: [{
            "id": 9, "nombre": "Rosa", "rol": "taller", "vistas": 12,
            "para_ti": "14/12 09:30", "entrada": "", "celular": "9···789",
            "wa": "https://wa.me/51999999999",
        }]
        bot.manage_nube = lambda *args: ""  # fuerza fallback a BD local
        try:
            cmd_activos(123)
        finally:
            bot.enviar = original_enviar
            bot.filas_activas = original_filas
            bot.manage_nube = original_nube

        texto, teclado, html = enviados[0]
        self.assertTrue(html)
        self.assertIn("Rosa", texto)
        self.assertIn("12x Para ti", texto)
        self.assertIn("BD local", texto)
