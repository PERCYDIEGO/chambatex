"""Percy 03-12-2026: el aviso del cliente «Busco taller» lleva foto(s) y/o video de la muestra para cotizar."""
import shutil
import tempfile
from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from avisos.models import Aviso, AvisoAdjunto
from cuentas.models import Usuario
from directorio.models import Zona

MEDIA = tempfile.mkdtemp(prefix="chambatex-muestra-")


def foto(nombre="muestra.jpg"):
    b = BytesIO()
    Image.new("RGB", (900, 700), (200, 30, 30)).save(b, "JPEG")
    return SimpleUploadedFile(nombre, b.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=MEDIA)
class AvisoMuestraTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955000901", "Marca Ana", rol="cliente", celular_verificado=True)
        self.client.force_login(self.u)
        self.datos = {"tipo": "taller", "titulo": "Busco taller para 300 polos", "zona": self.zona.pk, "detalle": "Algodón"}

    def test_sin_muestra_no_publica(self):
        r = self.client.post("/avisos/nuevo/", self.datos)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Sube al menos una foto de la muestra")
        self.assertFalse(Aviso.objects.exists())

    def test_con_fotos_publica_y_se_ven(self):
        r = self.client.post("/avisos/nuevo/", {**self.datos, "fotos": [foto("a.jpg"), foto("b.jpg")]})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        a = Aviso.objects.get()
        self.assertEqual(a.adjuntos.filter(tipo="foto").count(), 2)
        self.assertTrue(a.adjuntos.first().archivo.name.endswith(".webp"))  # limpia: sin EXIF y liviana
        self.assertContains(self.client.get(f"/avisos/{a.pk}/"), "Muestra que dejó el cliente")

    def test_mas_de_4_fotos_no(self):
        r = self.client.post("/avisos/nuevo/", {**self.datos, "fotos": [foto(f"{i}.jpg") for i in range(5)]})
        self.assertContains(r, "Sube hasta 4 fotos")

    def test_solo_video_vale(self):
        video = SimpleUploadedFile("v.mp4", b"\x00\x00\x00\x18ftypmp42" + b"0" * 2000, content_type="video/mp4")
        r = self.client.post("/avisos/nuevo/", {**self.datos, "video": video})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        self.assertEqual(AvisoAdjunto.objects.get().tipo, "video")
        self.assertContains(self.client.get(f"/avisos/{Aviso.objects.get().pk}/"), "<video")

    def test_video_de_otro_tipo_no(self):
        r = self.client.post("/avisos/nuevo/", {**self.datos, "video": SimpleUploadedFile("v.exe", b"MZ", content_type="application/x-msdownload")})
        self.assertContains(r, "Sube el video en MP4 o MOV")

    def test_ruta_de_video_ajena_no_vale(self):
        r = self.client.post("/avisos/nuevo/", {**self.datos, "video_ruta": "muestras/u999/" + "a" * 32 + ".mp4"})
        self.assertContains(r, "No pudimos recibir el video")

    def test_ruta_de_video_propia_subida_vale(self):
        ruta = f"muestras/u{self.u.pk}/" + "b" * 32 + ".mp4"
        with patch("avisos.muestras.almacen_videos") as alm:
            alm.return_value.info.return_value = (5_000_000, "video/mp4")
            r = self.client.post("/avisos/nuevo/", {**self.datos, "video_ruta": ruta})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        self.assertEqual(AvisoAdjunto.objects.get().archivo.name, ruta)

    def test_ruta_que_no_es_video_se_borra(self):
        ruta = f"muestras/u{self.u.pk}/" + "c" * 32 + ".mp4"
        with patch("avisos.muestras.almacen_videos") as alm:
            alm.return_value.info.return_value = (2000, "text/html")
            r = self.client.post("/avisos/nuevo/", {**self.datos, "video_ruta": ruta})
            alm.return_value.delete.assert_called_once_with(ruta)
        self.assertContains(r, "Sube un video MP4 o MOV")

    def test_otros_avisos_no_piden_muestra(self):
        u = Usuario.objects.create_user("955000902", "Taller Luis", rol="taller", celular_verificado=True)
        from directorio.models import Perfil
        Perfil.objects.create(tipo="taller", nombre="Taller Luis", dueno=u, descripcion="Polos", zona=self.zona)
        self.client.force_login(u)
        r = self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Busco remalladora", "zona": self.zona.pk,
                                                "detalle": "Destajo"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])

    def test_firmar_video_local_y_limites(self):
        r = self.client.post("/avisos/video/firmar/", {"tipo": "video/mp4", "tamano": 1000})
        self.assertEqual(r.json(), {"directo": False})
        r = self.client.post("/avisos/video/firmar/", {"tipo": "video/mp4", "tamano": 60 * 1024 * 1024})
        self.assertIn("50 MB", r.json()["error"])
