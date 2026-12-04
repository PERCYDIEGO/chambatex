"""Horas pico de leads para el botón «⏰ Horas pico» del bot (01-12-2026, revisado por council)."""
import json
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from django.test import SimpleTestCase

from publicidad import horas_pico as hp

LIMA = hp.LIMA
AHORA = datetime(2026, 12, 1, 18, 0, tzinfo=LIMA)  # martes


def lead(red, dias_atras, hora, tipo="taller", personal=""):
    momento = (AHORA - timedelta(days=dias_atras)).replace(hour=hora, minute=10, second=7)
    return {"red": red, "momento": momento, "tipo": tipo, "contrata_personal": personal}


class FranjasTests(SimpleTestCase):
    def test_mejores_franjas_sin_solaparse_y_en_horario(self):
        conteo = Counter({9: 10, 10: 8, 11: 7, 18: 9, 19: 6, 3: 50})
        self.assertEqual(hp.mejores_franjas(conteo, n=2), [(9, 18), (18, 15)])

    def test_conteo_ignora_la_madrugada(self):
        self.assertEqual(hp.conteo_por_hora([lead("facebook", 1, 3)]), Counter())

    def test_pico_claro_exige_margen(self):
        self.assertTrue(hp.pico_claro([(9, 30), (14, 20)]))
        self.assertFalse(hp.pico_claro([(9, 30), (14, 28)]))

    def test_hora_de_envio_media_hora_antes(self):
        self.assertEqual(hp.hora_de_envio(9), "08:30")


class HorarioPorVideoTests(SimpleTestCase):
    def test_cada_video_usa_su_publico(self):
        leads = [lead("facebook", d % 20 + 1, 11, "cliente") for d in range(50)]
        leads += [lead("facebook", d % 20 + 1, 16, "trabajador") for d in range(50)]
        leads += [lead("facebook", d % 20 + 1, 9) for d in range(300)]  # talleres: no mandan
        horarios = {h["video"]: h["redes"]["facebook"] for h in hp.horario_por_video(leads)}
        self.assertEqual(horarios["clientes"]["hora"], "09:30")   # franja 10-12 → 30 min antes
        self.assertEqual(horarios["maquinista"]["hora"], "14:30")
        self.assertEqual(horarios["personal"]["motivo"], "pocos datos")

    def test_proximo_lanzamiento_hoy_o_manana(self):
        horarios = [{"etiqueta": "Clientes", "redes": {"facebook": {"hora": "19:30"}, "whatsapp": {"hora": None}}},
                    {"etiqueta": "Máquinas", "redes": {"facebook": {"hora": "08:30"}, "whatsapp": {"hora": None}}}]
        self.assertEqual(hp.proximo_lanzamiento(horarios, AHORA)["hora"], "19:30")
        tarde = AHORA.replace(hour=20)
        p = hp.proximo_lanzamiento(horarios, tarde)
        self.assertEqual((p["cuando"], p["hora"]), ("mañana miércoles", "08:30"))


class AnalisisTests(SimpleTestCase):
    def test_vista_hoy_usa_el_mismo_dia_de_la_semana(self):
        leads = [lead("facebook", 7 * s, 18) for s in (1, 2, 3) for _ in range(10)]
        leads += [lead("facebook", 1, 9) for _ in range(40)]
        fb = hp.analizar(leads, AHORA, "hoy")["redes"][0]
        self.assertIn("3 últimos martes", fb["fuente"])
        self.assertEqual(fb["franjas"][0][0], 17)
        self.assertEqual(hp.analizar(leads, AHORA, "14")["redes"][0]["franjas"][0][0], 8)

    def test_pocos_leads_no_inventa_pico(self):
        texto = hp.texto_telegram(hp.analizar([lead("tiktok", 1, 10) for _ in range(5)], AHORA, "14"))
        self.assertIn("muy pocos leads", texto)
        self.assertIn("Todavía no hay un horario claro", texto)


class CargaTests(SimpleTestCase):
    def _cargar(self, filas):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "avisos.jsonl"
            ruta.write_text("\n".join(json.dumps(f) for f in filas) + "\nno-json\n", encoding="utf-8")
            return hp.cargar_leads(28, AHORA, ruta)

    def test_descarta_horas_no_confiables_y_duplicados(self):
        filas = [
            {"red": "whatsapp", "tipo": "cliente", "autor": "Ana", "texto": "busco taller",
             "fecha_publicacion": "2026-12-01T09:15:00", "capturado": "2026-12-01T10:00:00-05:00"},
            {"red": "whatsapp", "tipo": "cliente", "autor": "ana", "texto": "busco  taller",  # duplicado
             "fecha_publicacion": "2026-12-01T09:15:00", "capturado": "2026-12-01T10:01:00-05:00"},
            {"red": "facebook", "tipo": "taller", "autor": "B", "texto": "x",  # OCR sin a.m./p.m. (seg :00)
             "fecha_publicacion": "2026-11-30T03:10:00-05:00", "capturado": "2026-11-30T16:59:00-05:00"},
            {"red": "facebook", "tipo": "taller", "autor": "C", "texto": "y",  # copió la hora del buscador
             "fecha_publicacion": "2026-11-30T14:00:07-05:00", "capturado": "2026-11-30T14:00:09-05:00"},
            {"red": "facebook", "tipo": "taller", "autor": "D", "texto": "z",  # hora exacta: vale
             "fecha_publicacion": "2026-11-30T14:00:07-05:00", "capturado": "2026-11-30T18:00:00-05:00"},
            {"red": "facebook", "tipo": "taller", "fecha_publicacion": "2026-08-01T10:00:07-05:00"},  # viejo
        ]
        leads = self._cargar(filas)
        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[0]["momento"].hour, 9)

    def test_sin_archivo_avisa(self):
        with self.assertRaises(hp.SinDatos):
            hp.cargar_leads(28, AHORA, Path("no-existe.jsonl"))
