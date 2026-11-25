"""Chat interno: acceso solo de participantes, adjuntos privados, envío por fetch y canal Realtime."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from chat.models import Bloqueo, Mensaje
from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario

FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ChatTests(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
        self.beto = Usuario.objects.create_user("912345678", "Beto Maquinista", rol="maquinista", celular_verificado=True)
        self.intruso = Usuario.objects.create_user("955555555", "Intruso", celular_verificado=True)
        self.conv, creada, err = obtener_o_crear_directa(self.ana, self.beto)
        assert creada and not err

    def test_misma_conversacion_no_se_duplica(self):
        conv, creada, _ = obtener_o_crear_directa(self.beto, self.ana)
        self.assertFalse(creada)
        self.assertEqual(conv.pk, self.conv.pk)

    def test_solo_participantes_ven_la_conversacion(self):
        self.client.force_login(self.intruso)
        self.assertEqual(self.client.get(reverse("chat:detalle", args=[self.conv.pk])).status_code, 404)
        self.client.force_login(self.beto)
        self.assertEqual(self.client.get(reverse("chat:detalle", args=[self.conv.pk])).status_code, 200)

    def test_enviar_por_fetch_y_sondeo(self):
        self.client.force_login(self.ana)
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "Hola Beto"}, **FETCH)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["ok"])
        self.client.force_login(self.beto)
        d = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + "?desde=0", **FETCH).json()
        self.assertEqual(len(d["mensajes"]), 1)
        self.assertIn("Hola Beto", d["mensajes"][0]["html"])
        self.assertFalse(d["mensajes"][0]["propio"])

    def test_mensaje_vacio_da_error_por_fetch(self):
        self.client.force_login(self.ana)
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "  "}, **FETCH)
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json()["errores"])

    def test_bloqueado_no_puede_enviar(self):
        Bloqueo.objects.create(bloqueador=self.beto, bloqueado=self.ana)
        self.client.force_login(self.ana)
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "hola"}, **FETCH)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Mensaje.objects.exists())

    def test_adjunto_privado_solo_para_participantes(self):
        self.client.force_login(self.ana)
        pdf = SimpleUploadedFile("cotizacion.pdf", b"%PDF-1.4 prueba", content_type="application/pdf")
        self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "", "adjunto": pdf}, **FETCH)
        msg = Mensaje.objects.get()
        self.assertNotIn("/media/", msg.adjunto.storage.base_location.as_posix() if hasattr(msg.adjunto.storage.base_location, "as_posix") else str(msg.adjunto.storage.base_location))
        url = reverse("chat:adjunto", args=[msg.id])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.client.force_login(self.intruso)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_adjunto_tipo_no_permitido(self):
        self.client.force_login(self.ana)
        html = SimpleUploadedFile("x.html", b"<script>alert(1)</script>", content_type="text/html")
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"adjunto": html}, **FETCH)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Mensaje.objects.exists())

    def test_token_realtime_sin_configurar(self):
        self.client.force_login(self.ana)
        with override_settings(SUPABASE_URL="", SUPABASE_ANON_KEY="", SUPABASE_SERVICE_KEY=""):
            r = self.client.get(reverse("chat:realtime_token") + f"?conv={self.conv.pk}")
        self.assertEqual(r.status_code, 503)

    @override_settings(SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="anon", SUPABASE_SERVICE_KEY="srv")
    def test_canal_realtime_solo_participante_y_secreto(self):
        from chat.realtime import canal_de
        self.client.force_login(self.intruso)
        self.assertEqual(self.client.get(reverse("chat:realtime_token") + f"?conv={self.conv.pk}").status_code, 403)
        self.client.force_login(self.ana)
        d = self.client.get(reverse("chat:realtime_token") + f"?conv={self.conv.pk}").json()
        self.assertEqual(d["canal"], canal_de(self.conv.pk))
        self.assertEqual(len(d["canal"]), len("chat-") + 32)
        self.assertNotEqual(canal_de(self.conv.pk), canal_de(self.conv.pk + 1))

    @override_settings(SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="anon", SUPABASE_SERVICE_KEY="srv")
    def test_enviar_avisa_por_broadcast_sin_texto(self):
        from unittest import mock
        self.client.force_login(self.ana)
        with mock.patch("chat.realtime.urllib.request.urlopen") as abrir:
            abrir.return_value.__enter__.return_value.status = 202
            self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "secreto del taller"}, **FETCH)
        req = abrir.call_args[0][0]
        self.assertTrue(req.full_url.endswith("/realtime/v1/api/broadcast"))
        self.assertNotIn(b"secreto del taller", req.data)

    def test_si_broadcast_falla_el_mensaje_igual_se_guarda(self):
        from unittest import mock
        self.client.force_login(self.ana)
        with override_settings(SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="a", SUPABASE_SERVICE_KEY="s"),                 mock.patch("chat.realtime.urllib.request.urlopen", side_effect=OSError("caído")):
            r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "hola"}, **FETCH)
        self.assertTrue(r.json()["ok"])
        self.assertEqual(Mensaje.objects.count(), 1)


class ChatCouncilTests(TestCase):
    """Arreglos del council: bloqueo en los 2 sentidos, reporte sin duplicados, fotos sin EXIF, PDF real, bandeja."""

    def setUp(self):
        self.ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
        self.beto = Usuario.objects.create_user("912345678", "Beto Maquinista", rol="maquinista", celular_verificado=True)
        self.conv, _, _ = obtener_o_crear_directa(self.ana, self.beto)

    def test_quien_bloquea_tampoco_puede_escribir(self):
        Bloqueo.objects.create(bloqueador=self.ana, bloqueado=self.beto)
        self.client.force_login(self.ana)
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "hola"}, **FETCH)
        self.assertEqual(r.status_code, 403)

    @override_settings(SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="a", SUPABASE_SERVICE_KEY="s")
    def test_sin_token_realtime_si_hay_bloqueo(self):
        Bloqueo.objects.create(bloqueador=self.beto, bloqueado=self.ana)
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse("chat:realtime_token") + f"?conv={self.conv.pk}").status_code, 403)

    def test_reporte_por_fetch_sin_duplicar(self):
        from chat.models import Reporte
        m = Mensaje.objects.create(conversacion=self.conv, autor=self.beto, texto="spam")
        self.client.force_login(self.ana)
        for _ in range(2):
            r = self.client.post(reverse("chat:reportar", args=[m.id]), {"motivo": "Contenido inapropiado"}, **FETCH)
            self.assertTrue(r.json()["ok"])
        self.assertEqual(Reporte.objects.count(), 1)

    def test_foto_sin_exif_y_pdf_falso(self):
        from io import BytesIO
        from PIL import Image
        img = Image.new("RGB", (40, 40), "red")
        exif = Image.Exif(); exif[0x010F] = "Celular de Ana"; exif[0x0110] = "Lat -12.05"  # marca/modelo
        buf = BytesIO(); img.save(buf, "JPEG", exif=exif)
        self.client.force_login(self.ana)
        foto = SimpleUploadedFile("taller.jpg", buf.getvalue(), content_type="image/jpeg")
        self.assertEqual(self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"adjunto": foto}, **FETCH).status_code, 200)
        m = Mensaje.objects.get()
        self.assertEqual(m.adjunto_nombre, "taller.webp")
        with m.adjunto.open("rb") as f:
            self.assertFalse(Image.open(f).getexif())
        falso = SimpleUploadedFile("cotizacion.pdf", b"<html>no</html>", content_type="application/pdf")
        self.assertEqual(self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"adjunto": falso}, **FETCH).status_code, 400)
        foto_falsa = SimpleUploadedFile("x.png", b"<svg onload=alert(1)>", content_type="image/png")
        self.assertEqual(self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"adjunto": foto_falsa}, **FETCH).status_code, 400)

    def test_bandeja_muestra_ultimo_y_sin_leer(self):
        Mensaje.objects.create(conversacion=self.conv, autor=self.beto, texto="¿Tienes cupo para 300 polos?")
        self.client.force_login(self.ana)
        html = self.client.get(reverse("chat:bandeja")).content.decode()
        self.assertIn("¿Tienes cupo para 300 polos?", html)
        self.assertIn("1 sin leer", html)
        self.client.get(reverse("chat:detalle", args=[self.conv.pk]))
        self.assertNotIn("sin leer", self.client.get(reverse("chat:bandeja")).content.decode())
