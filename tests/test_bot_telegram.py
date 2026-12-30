"""Bot de Telegram con Telegram y monitor simulados: botones, publicidad por el monitor y errores visibles."""
from unittest.mock import patch

from django.test import TestCase

from telegram_bot import bot

INLINE = "inline_keyboard"


def red(**cambios):
    return {"estado": "activa", "cupo_ahora": 2, "motivo": "Lista", "en_curso": False, "prueba_disponible": True,
            "ultima": {"inicio": "ayer"}, **cambios}


def campanas(**redes):
    return {"campanas": [{"id": "otra", "marca": "Otra", "redes": {"whatsapp": red()}},
                         {"id": "c1", "marca": bot.MONITOR_MARCA, "redes": redes}]}


class BotTests(TestCase):
    def setUp(self):
        self.enviados = []
        for objeto, nombre, valor in (
                (bot, "tg", self.tg), (bot, "ESTADO", {}), (bot, "guardar_estado", lambda: None),
                (bot, "log", lambda _t: None), (bot, "manage_nube", lambda *_a: ""), (bot, "OWNER_ID", 1)):
            p = patch.object(objeto, nombre, valor)
            p.start()
            self.addCleanup(p.stop)

    def tg(self, metodo, datos=None, timeout=0):
        self.enviados.append((metodo, datos or {}))
        return {"message_id": 7}

    def tocar(self, dato):
        bot.manejar_actualizacion({"callback_query": {"id": "q", "data": dato,
                                                      "message": {"chat": {"id": 1}, "message_id": 5}}})

    def escribir(self, texto):
        bot.manejar_actualizacion({"message": {"chat": {"id": 1}, "text": texto}})

    def textos(self):
        return "\n".join(d.get("text", "") for _m, d in self.enviados)

    # --- publicidad
    def publicar(self, boton, respuesta):
        pedidos = []

        def monitor(ruta, datos=None):
            if datos is None:
                return respuesta
            pedidos.append((ruta, datos))
            return {"ok": True}
        with patch.object(bot, "monitor", monitor), patch.object(bot.threading, "Thread") as hilo:
            self.tocar(boton)
        return pedidos, hilo

    def test_modo_dios_publica_solo_en_redes_listas(self):
        pedidos, hilo = self.publicar("lanz:diosok:", campanas(
            facebook=red(), whatsapp=red(cupo_ahora=0, motivo="En descanso"), tiktok=red()))
        self.assertEqual(pedidos, [
            ("publicidad-lanzar", {"campana": "c1", "red": "facebook", "confirmar": True, "dios": True}),
            ("publicidad-lanzar", {"campana": "c1", "red": "whatsapp", "confirmar": True, "dios": True}),
        ])
        self.assertIn("modo dios", self.textos().lower())
        hilo.assert_called_once()

    def test_modo_dios_de_una_red_no_toca_la_otra(self):
        for elegida in ("whatsapp", "facebook"):
            for accion, ruta in (("diosok", "publicidad-lanzar"), ("sim", "publicidad-simular")):
                with self.subTest(red=elegida, accion=accion):
                    pedidos, _ = self.publicar(f"lanz:{accion}:{elegida}", campanas(facebook=red(), whatsapp=red()))
                    self.assertEqual([(r, d["red"]) for r, d in pedidos], [(ruta, elegida)])
                    if accion == "diosok":
                        self.assertTrue(pedidos[0][1].get("dios"))
                    else:
                        self.assertNotIn("dios", pedidos[0][1])

    def test_red_que_la_campana_no_tiene_no_lanza_la_otra(self):
        pedidos, _ = self.publicar("lanz:diosok:whatsapp", campanas(facebook=red()))
        self.assertEqual(pedidos, [])
        self.assertIn("no tiene WhatsApp", self.textos())

    def test_elegir_la_red_pide_confirmar_esa_red(self):
        for pedir, elegida in ((lambda: self.tocar("lanz:dios:facebook"), "facebook"),
                               (lambda: self.escribir("/lanzar whatssap"), "whatsapp")):
            self.enviados.clear()
            pedir()
            self.assertIn(f"lanz:diosok:{elegida}", str(self.enviados))

    def test_red_pausada_no_se_publica(self):
        pedidos, hilo = self.publicar("lanz:diosok:", campanas(whatsapp=red(estado="pausada", motivo="Pausada")))
        self.assertEqual(pedidos, [])
        hilo.assert_not_called()
        self.assertIn("No se lanzó nada", self.textos())

    def test_simular_nunca_publica(self):
        pedidos, _ = self.publicar("lanz:sim:", campanas(facebook=red()))
        self.assertEqual([p[0] for p in pedidos], ["publicidad-simular"])

    def test_boton_de_mensaje_viejo_pide_confirmar(self):
        pedidos, _ = self.publicar("lanz:real:maquinista", campanas(facebook=red()))
        self.assertEqual(pedidos, [])
        self.assertIn("lanz:diosok:", str(self.enviados))

    def test_monitor_apagado_lo_dice_y_no_lanza_nada(self):
        with patch.object(bot.urllib.request, "urlopen", side_effect=OSError), \
                patch.object(bot.subprocess, "Popen") as popen:
            self.tocar("lanz:diosok:")
            self.escribir("/lanzar")
        popen.assert_not_called()
        self.assertEqual(self.textos().count("no responde"), 2)

    def test_avisa_el_resultado(self):
        respuestas = iter([campanas(facebook=red(en_curso=True)), campanas(facebook=red(
            ultima={"inicio": "hoy", "ok": 1, "fallos": 1, "motivo": "no es miembro"}))])
        with patch.object(bot, "monitor", lambda _r: next(respuestas)), patch.object(bot.time, "sleep"):
            bot.vigilar_publicidad(1, {"facebook": "ayer"})
        self.assertIn("⚠️ Facebook terminó: 1 bien, 1 con falla. no es miembro", self.textos())

    def test_avisa_si_se_cae_sin_resultado(self):
        with patch.object(bot, "monitor", lambda _r: campanas(facebook=red())), patch.object(bot.time, "sleep"):
            bot.vigilar_publicidad(1, {"facebook": "ayer"})
        self.assertIn("se detuvo sin dejar resultado", self.textos())

    # --- mensajes
    def test_editar_no_manda_el_teclado_fijo(self):
        bot.editar(1, 5, "Cancelado & listo", bot.MAIN_KB)
        self.assertNotIn("reply_markup", self.enviados[0][1])
        self.assertEqual(self.enviados[0][1]["text"], "Cancelado & listo")

    def test_enviar_devuelve_el_id(self):
        self.assertEqual(bot.enviar(1, "hola"), 7)

    def test_error_en_un_boton_se_ve(self):
        with patch.dict(bot.ACCIONES, {"a:fichas": lambda c, a: 1 / 0}):
            self.tocar("a:fichas")
        self.assertIn("Error con ese botón", self.textos())

    # --- cargar lead
    def test_boton_del_menu_sale_de_cargar_lead(self):
        bot.ESTADO["wizard"] = {"paso": "texto"}
        self.escribir("📁 Fichas")
        self.assertNotIn("wizard", bot.ESTADO)
        self.assertNotIn("WhatsApp de 9", self.textos())

    def test_zona_escrita_sin_tocar_boton(self):
        bot.ESTADO["wizard"] = {"paso": "zona", "tipo": "taller"}
        with patch.object(bot.AGENTE, "pedir") as agente:
            self.escribir("Zona que no existe")
        agente.assert_not_called()
        self.assertIn("No encontré esa zona", self.textos())

    def test_guardar_sin_lead_pendiente(self):
        with patch.object(bot.carga_manual, "cargar") as cargar:
            self.tocar("lead:guardar")
        cargar.assert_not_called()

    # --- recorrido completo
    def test_todos_los_comandos_y_botones_responden(self):
        sin_efecto = patch.multiple(bot, monitor=lambda _r, _d=None: campanas(facebook=red()),
                                    leer_leads_buzon=lambda *_a, **_k: [])
        with sin_efecto, patch.object(bot.threading, "Thread"), patch.object(bot.subprocess, "Popen"), \
                patch.object(bot.subprocess, "run"), patch.object(bot.AGENTE, "pedir") as agente, \
                patch.object(bot.horas_pico, "reporte", return_value="pico"):
            for texto in [*bot.COMANDOS_TEXTO, *bot.BOTONES_TEXTO,
                          *(b["text"] for fila in bot.MAIN_KB["keyboard"] for b in fila)]:
                self.probar(texto, lambda: self.escribir(texto))
            for dato in [*bot.ACCIONES, "a:mas", "a:nuevo", "a:stop", "x:cancel", "buzon:refrescar", "lw:nuevo",
                         "pico:14", "lanz:dios:", "lanz:x", "v:pedir", "k:pedir"]:
                self.probar(dato, lambda: self.tocar(dato))
        agente.assert_not_called()

    def probar(self, nombre, accion):
        with self.subTest(nombre):
            bot.ESTADO.clear()
            self.enviados.clear()
            accion()
            self.assertTrue([m for m, _d in self.enviados if m != "answerCallbackQuery"], "no respondió nada")
            self.assertNotIn("Error", self.textos())
