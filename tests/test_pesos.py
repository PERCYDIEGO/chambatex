"""Pesos, tema y tope de la publicidad de ChambaTex (Percy 01-12-2026)."""
import random
import sys
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

BASE = Path(__file__).resolve().parent.parent / "publicidad"
sys.path.insert(0, str(BASE))

import pesos  # noqa: E402

IDS = ["clientes", "maquinista", "personal", "maquinas_compra", "maquinas_venta", "presentacion"]


class PesosTests(SimpleTestCase):
    def test_cargar_pesos_normaliza_a_uno(self):
        cargados = pesos.cargar_pesos()
        assert set(cargados) == {"facebook", "whatsapp", "tiktok"}
        for red, vector in cargados.items():
            assert abs(sum(vector.values()) - 1.0) < 1e-9, red
            assert len(vector) == 6

    def test_cargar_videos_son_los_cinco_por_publico_y_la_presentacion(self):
        assert [v["id"] for v in pesos.cargar_videos()] == IDS

    def test_video_por_tema_reconoce_a_quien_busca_taller(self):
        assert pesos.video_por_tema("Hola, busco taller para confeccionar polos") == "clientes"

    def test_video_por_tema_reconoce_venta_de_maquina(self):
        assert pesos.video_por_tema("Vendo remalladora en buen estado") == "maquinas_venta"

    def test_video_por_tema_sin_coincidencia_devuelve_none(self):
        assert pesos.video_por_tema("buenos dias a todos") is None

    def test_mensaje_de_video(self):
        assert "taller" in pesos.mensaje_de_video("clientes").lower()

    def test_elegir_video_usa_el_tema_si_esta_bajo_el_tope(self):
        vector = {i: 0.2 for i in IDS}
        assert pesos.elegir_video(vector, {}, "facebook", tema_video="personal") == "personal"

    def test_elegir_video_ignora_tema_si_llego_al_tope(self):
        vector = {"clientes": 0.0, "personal": 1.0}
        estado = {"facebook": {"personal": {"conteo": 3}}}
        assert pesos.elegir_video(vector, estado, "facebook", tope=3, tema_video="personal") == "clientes"

    def test_elegir_video_respeta_el_peso(self):
        vector = {"a": 1.0, "b": 0.0, "c": 0.0}
        rng = random.Random(0)
        for _ in range(20):
            assert pesos.elegir_video(vector, {}, "facebook", rng=rng) == "a"

    def test_elegir_video_salta_los_que_llegaron_al_tope(self):
        vector = {"a": 0.5, "b": 0.5}
        estado = {"facebook": {"a": {"conteo": 3}}}
        rng = random.Random(0)
        for _ in range(20):
            assert pesos.elegir_video(vector, estado, "facebook", tope=3, rng=rng) == "b"

    def test_elegir_video_reinicia_cuando_todos_estan_al_tope(self):
        vector = {"a": 0.5, "b": 0.5}
        estado = {"facebook": {"a": {"conteo": 3}, "b": {"conteo": 3}}}
        assert pesos.elegir_video(vector, estado, "facebook", tope=3, rng=random.Random(0)) in {"a", "b"}

    def test_registrar_publicacion_suma_conteo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            original = pesos.ESTADO_PATH
            pesos.ESTADO_PATH = Path(carpeta) / "estado.json"
            try:
                estado = {}
                pesos.registrar_publicacion(estado, video_id="personal", red="whatsapp")
                pesos.registrar_publicacion(estado, video_id="personal", red="whatsapp")
                assert estado["whatsapp"]["personal"]["conteo"] == 2
                assert (Path(carpeta) / "estado.json").exists()
            finally:
                pesos.ESTADO_PATH = original

    def test_pesos_dan_mas_peso_a_clientes_personal_y_maquinista(self):
        cargados = pesos.cargar_pesos()
        for red, vector in cargados.items():
            for vid in ("clientes", "personal", "maquinista"):
                assert vector[vid] >= 0.2, (red, vid, vector[vid])
                assert vector[vid] > vector["maquinas_compra"], (red, vid)
                assert vector[vid] > vector["maquinas_venta"], (red, vid)

    def test_elegir_video_para_textos_prioriza_el_tema_aunque_pese_poco(self):
        vector = {"clientes": 0.9, "maquinas_venta": 0.1}
        assert pesos.elegir_video_para_textos(
            "Vendo remalladora en buen estado", vector, {}, "whatsapp") == "maquinas_venta"

    def test_sin_tema_va_la_presentacion_por_defecto(self):
        # Percy 08-12-2026: grupo que no habla de un tema de los otros 5 videos → presentación general
        assert pesos.video_por_defecto() == "presentacion"
        vector = {"clientes": 0.9, "presentacion": 0.1}
        estado = {"whatsapp": {"presentacion": {"conteo": 99}}}  # el video por defecto no tiene tope
        for _ in range(10):
            assert pesos.elegir_video_para_textos(
                "buenos dias a todos", vector, estado, "whatsapp") == "presentacion"

    def test_con_tema_no_va_la_presentacion(self):
        vector = {"clientes": 0.1, "presentacion": 0.9}
        assert pesos.elegir_video_para_textos("busco taller para 300 polos", vector, {}, "whatsapp") == "clientes"

    def test_elegir_video_para_textos_sin_tema_usa_el_peso(self):
        vector = {"clientes": 1.0, "maquinas_venta": 0.0}
        rng = random.Random(0)
        for _ in range(10):
            assert pesos.elegir_video_para_textos(
                "buenos dias a todos", vector, {}, "whatsapp", rng=rng) == "clientes"

    def test_armar_campana_usa_el_video_y_su_texto(self):
        import publicidad.lanzar_publicidad as lanzar

        video = [v for v in lanzar.cargar_videos() if v["id"] == "personal"][0]
        camp = lanzar.armar_campana(video)
        assert camp["id"] == "chambatex-video-personal"
        assert camp["video_whatsapp"].endswith("chambatex_onb_taller_personal.mp4")
        assert camp["imagenes"] == [camp["video_whatsapp"]]
        # el enlace del mensaje es el corto de su video y red (02-12-2026)
        assert camp["datos"]["mensajes"] == [lanzar.mensaje_de_video("personal").replace(
            "www.chambatex.pe", "www.chambatex.pe/w/personal", 1)]
        assert "www.chambatex.pe/f/personal" in lanzar.armar_campana(video, "facebook")["datos"]["mensajes"][0]
