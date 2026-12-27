"""El envío a Facebook publica de verdad, registra solo lo que salió y para si hay bloqueo."""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facebook_bot  # noqa: E402
import fb_verificacion  # noqa: E402
import lanzar_publicidad as lp  # noqa: E402
import publicar  # noqa: E402
import whatsapp_publicar  # noqa: E402


class EnvioFacebookTest(unittest.TestCase):
    def enviar(self, respuestas, textos=(), bloqueo="", pausa=False):
        bot = MagicMock()
        bot.publicar_en_grupo.side_effect = [SimpleNamespace(ok=ok, detalle=d) for ok, d in respuestas]
        bot.leer_publicaciones.return_value = list(textos)
        bot.bloqueo_actual.return_value = bloqueo
        abierto = MagicMock()
        abierto.__enter__.return_value = bot
        abierto.__exit__.return_value = False
        plan = [{"grupo": f"g{i}", "url": f"https://www.facebook.com/groups/{i}"} for i in range(len(respuestas))]
        captura, salida = MagicMock(), io.StringIO()
        with patch.object(facebook_bot, "BotFacebook", return_value=abierto), \
                patch.object(publicar, "cargar_config", return_value={"pausa_publicaciones": {"activa": pausa}}), \
                patch.object(lp, "registrar_publicacion") as registrar, \
                patch.object(fb_verificacion, "avisar") as avisar, \
                patch.object(whatsapp_publicar, "esperar"), contextlib.redirect_stdout(salida):
            lp.publicar_facebook_por_contexto(plan, {}, lp.cargar_videos(), lp.cargar_pesos()["facebook"],
                                              {}, 3, None, captura)
        return bot, registrar, captura, avisar, salida.getvalue()

    def test_registra_y_manda_captura_solo_de_lo_publicado(self):
        bot, registrar, captura, _, salida = self.enviar([(True, "publicado"), (False, "no es miembro")])
        self.assertEqual(bot.publicar_en_grupo.call_count, 2)
        self.assertEqual(registrar.call_count, 1)
        self.assertEqual(captura.avisar_publicado.call_count, 1)
        self.assertRegex(salida, r"(?m)^[ \t]*OK\s+g0: publicado")
        self.assertRegex(salida, r"(?m)^[ \t]*FALLA g1: no es miembro")

    def test_video_y_mensaje_segun_lo_que_publica_el_grupo(self):
        _, registrar, _, _, _ = self.enviar([(True, "publicado")], ["Vendo máquina recta Juki"])
        self.assertEqual(registrar.call_args.kwargs["video_id"], "maquinas_venta")
        bot, registrar, _, _, _ = self.enviar([(True, "publicado")], ["Hola a todos"])
        self.assertEqual(registrar.call_args.kwargs["video_id"], "presentacion")
        self.assertIn("Conoce ChambaTex", bot.publicar_en_grupo.call_args.args[1])

    def test_bloqueo_detiene_la_tanda_y_avisa(self):
        bot, _, _, avisar, _ = self.enviar([(False, "x"), (True, "y")], bloqueo="verificacion")
        self.assertEqual(bot.publicar_en_grupo.call_count, 1)
        avisar.assert_called_once()

    def test_en_pausa_no_publica(self):
        bot, *_ = self.enviar([(True, "x")], pausa=True)
        bot.publicar_en_grupo.assert_not_called()


if __name__ == "__main__":
    unittest.main()
