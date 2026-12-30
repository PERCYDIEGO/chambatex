import copy
import io
import os
import sys
import unittest
from contextlib import nullcontext, redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from publicidad import pesos

with patch("pathlib.Path.mkdir"):
    from publicidad import lanzar_publicidad


class TopeDiarioTest(unittest.TestCase):
    def test_ignora_estado_viejo_o_de_otro_dia(self):
        for dia in (None, "2026-12-20"):
            with self.subTest(dia=dia), patch.object(pesos, "dia_en_lima", return_value="2026-12-21"):
                estado = {"whatsapp": {"maquinista": {"conteo": 60}}}
                if dia:
                    estado["dia"] = dia
                self.assertTrue(pesos.puedo_publicar(estado, video_id="maquinista", red="whatsapp"))

    def test_tres_envios_de_hoy_llegan_al_tope(self):
        estado = {"whatsapp": {"maquinista": {"conteo": 60}}}
        with (
            patch.object(pesos, "dia_en_lima", return_value="2026-12-21"),
            patch.object(pesos, "cargar_estado", side_effect=lambda: copy.deepcopy(estado)),
            patch.object(pesos, "guardar_estado") as guardar,
        ):
            for conteo in range(1, 4):
                self.assertTrue(pesos.puedo_publicar(estado, video_id="maquinista", red="whatsapp"))
                actual = pesos.registrar_publicacion(estado, video_id="maquinista", red="whatsapp")
                self.assertEqual(actual["conteo"], conteo)
            self.assertFalse(pesos.puedo_publicar(estado, video_id="maquinista", red="whatsapp"))
        guardar.assert_called_with(estado)

    def test_reinicia_a_medianoche_de_lima(self):
        estado = {"dia": "2026-12-20", "whatsapp": {"maquinista": {"conteo": 2}}}
        with patch.object(pesos, "ahora_iso", side_effect=[
            "2026-12-21T04:59:59+00:00", "2026-12-21T05:00:00+00:00",
        ]):
            ultimo = pesos.sumar_publicacion(estado, video_id="maquinista", red="whatsapp")
            self.assertEqual(ultimo["conteo"], 3)
            primero = pesos.sumar_publicacion(estado, video_id="maquinista", red="whatsapp")
            self.assertEqual(primero["conteo"], 1)
        self.assertEqual(estado["dia"], "2026-12-21")


class TemasWhatsAppTest(unittest.TestCase):
    @patch.dict(os.environ, {"CHAMBATEX_SIN_TELEGRAM": "1"})
    def test_tema_fijado_por_nombre_o_clave_sin_leer_y_con_tope(self):
        item = {"grupo": "Grupo de prueba", "clave": "grupo-prueba", "codigo": "", "url": ""}
        videos = [{"id": "maquinista", "temas": ["maquinista"]},
                  {"id": "clientes", "temas": ["busco taller"]}]
        pesos_wa = {"maquinista": 0.5, "clientes": 0.5}
        casos = (
            (item["grupo"], "maquinista", 0, "maquinista"),
            (item["clave"], "maquinista", 3, "clientes"),
            (item["clave"], "desconocido", 0, "clientes"),
        )
        for clave, tema, conteo, esperado in casos:
            with self.subTest(clave=clave, tema=tema, conteo=conteo):
                bot = Mock()
                bot.leer_mensajes.return_value = [SimpleNamespace(texto="busco taller")]
                bot.enviar.return_value = True
                bot._esperar_envio_completo.return_value = None
                modulos = {nombre: Mock() for nombre in (
                    "carteles_azar", "plantillas", "publicar", "whatsapp_estado", "whatsapp_publicar",
                )}
                modulos["publicar"].cargar_config.return_value = {}
                modulos["whatsapp_estado"]._TIPOS_CACHE = {}
                telegram = Mock()
                salida = io.StringIO()
                estado = {"dia": pesos.dia_en_lima(), "whatsapp": {"maquinista": {"conteo": conteo}}}
                with (
                    patch.dict(sys.modules, modulos),
                    patch.object(lanzar_publicidad, "pedir_whatsapp_a_la_escucha", return_value=nullcontext()),
                    patch.object(lanzar_publicidad, "abrir_bot_whatsapp", return_value=nullcontext(bot)),
                    patch.object(lanzar_publicidad, "armar_campana", return_value={"id": "campana"}),
                    patch.object(lanzar_publicidad, "registrar_publicacion"),
                    redirect_stdout(salida),
                ):
                    resultados = lanzar_publicidad.publicar_whatsapp_por_contexto(
                        [item], {}, videos, pesos_wa, estado, 3, None, "", telegram,
                        temas={clave: tema},
                    )
                self.assertTrue(resultados[0]["ok"])
                self.assertEqual(resultados[0]["video"], esperado)
                if tema == "maquinista":
                    bot.leer_mensajes.assert_not_called()
                    self.assertIn("tema fijado en el monitor", salida.getvalue())
                else:
                    bot.leer_mensajes.assert_called_once()

    @patch("subprocess.Popen")
    def test_reenvia_archivo_de_temas_al_proceso_de_whatsapp(self, popen):
        args = SimpleNamespace(tope=3, video=None, mensajes="", grupos=None, temas="mapa de temas.json")
        with redirect_stdout(io.StringIO()):
            lanzar_publicidad.lanzar_whatsapp_en_paralelo(args)
        self.assertEqual(popen.call_args.args[0][-2:], ["--temas", args.temas])
