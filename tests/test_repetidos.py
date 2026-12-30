import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.models import Aviso
from avisos.repetidos import normal
from sitio.buzon_consumidor import limpiar_captura, sincronizar
from sitio.models import RecepcionBuzon


class NormalTests(SimpleTestCase):
    def test_texto_repetido_dos_veces_es_el_mismo(self):
        a = "SE NECESITO COSTURERO PARA PEGAR 1500 BOLSILLO IGUAL A LA FOTO COMUNICARSE AL (oculto) SE NECESITO COSTURERO PARA PEGAR…"
        b = "SE NECESITO COSTURERO PARA PEGAR 1500 BOLSILLO IGUAL A LA FOTO COMUNICARSE AL (oculto)"
        self.assertEqual(normal(a), normal(b))

    def test_quita_el_ruido_sin_perder_el_afiche(self):
        ocr = "Taller de confección ofrece armado de polos y buzos"
        for prefijo in ("g\u034ff\n", "gf Mf8\n", "abc.com\nNombre de prueba\n", "ru\u034fido gf\nabc.com\nNombre\n"):
            with self.subTest(prefijo=prefijo):
                self.assertEqual(limpiar_captura(f"{prefijo}[Texto de la imagen] {ocr}")[0], ocr)
        caption = f"Escríbenos para cotizar\n[Texto de la imagen] {ocr}"
        self.assertEqual(limpiar_captura(caption)[0], caption)


class RepetidosBuzonTests(TestCase):
    OCR = "Taller de confección ofrece armado de polos y buzos para marcas, con entregas coordinadas"

    def importar(self, ocr="", *, dias=0, ficha="taller", mismo_caption=False, textos=None):
        tipo = "personal" if ficha == "personal" else "servicio"
        destino = {"id": "destino-prueba", "todos_los_nichos": True, "tipos": {
            tipo: {"clase": "aviso", "ficha": ficha, "aviso": tipo, "dias": 14}}}
        ahora = timezone.now()
        caption = "Escríbenos para cotizar tu siguiente pedido"
        alternativo = caption if mismo_caption else "Agenda abierta para atender pedidos esta semana"
        if textos is None:
            textos = (f"{caption}\n[Texto de la imagen] {self.OCR}", f"{alternativo}\n[Texto de la imagen] {ocr}")
        filas = [
            {"id": str(n), "tipo": tipo, "texto": texto, "contacto": "900000001",
             "url": f"https://www.facebook.com/groups/{n}/posts/{n}/",
             "capturado": (ahora - timedelta(days=dias if n == 1 else 0)).isoformat()}
            for n, texto in enumerate(textos, 1)
        ]
        with TemporaryDirectory() as carpeta, patch("sitio.buzon_consumidor.fotos_del_lote", return_value={}):
            ruta = Path(carpeta) / "buzon.jsonl"
            ruta.write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
            self.assertEqual(sincronizar(destino, ruta, limite=1)["confirmadas"], 1)
            self.assertEqual(sincronizar(destino, ruta)["confirmadas"], 1)

    def test_mismo_afiche_en_distintos_grupos_es_un_aviso(self):
        self.importar(self.OCR.upper(), dias=7)
        aviso = Aviso.objects.get()
        self.assertEqual(list(RecepcionBuzon.objects.values_list("objeto_id", flat=True)), [aviso.pk, aviso.pk])

    def test_mismo_afiche_con_palabras_extra_en_distintos_grupos_es_un_aviso(self):
        afiche = "LOTE DE 500 TOPS TEJIDOS PARA DAMA EN COLORES SURTIDOS"
        self.importar(dias=7, textos=(afiche, f"ESTE VERANO {afiche}"))
        aviso = Aviso.objects.get()
        self.assertEqual(list(RecepcionBuzon.objects.values_list("objeto_id", flat=True)), [aviso.pk, aviso.pk])

    def test_avisos_distintos_de_la_misma_ficha_no_se_juntan(self):
        self.importar(textos=("LOTE DE 500 TOPS TEJIDOS PARA DAMA EN COLORES SURTIDOS",
                              "ESTE VERANO VENDEMOS BOBINAS DE HILO INDUSTRIAL POR MAYOR"))
        avisos = Aviso.objects.all()
        self.assertEqual(avisos.count(), 2)
        self.assertEqual(len(set(avisos.values_list("perfil_id", "tipo"))), 1)

    def test_mismo_telefono_con_afiches_distintos_son_dos_avisos(self):
        self.importar("Servicio de armado de casacas impermeables y chalecos de trabajo por mayor", mismo_caption=True)
        self.assertEqual(Aviso.objects.count(), 2)

    def test_mismo_afiche_despues_de_una_semana_es_otro_aviso(self):
        self.importar(self.OCR, dias=8)
        self.assertEqual(Aviso.objects.count(), 2)

    def test_mismo_aviso_de_personal_despues_de_una_semana_es_otro_aviso(self):
        self.importar(self.OCR, dias=8, ficha="personal", mismo_caption=True)
        self.assertEqual(Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL).count(), 2)
