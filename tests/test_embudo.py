"""Claude 02-12-2026: embudo de registro (Percy: «¿no los estamos espantando?»)."""
from django.test import TestCase

from sitio.models import PasoEmbudo
from sitio.visitas import embudo_del_dia

UA = {"HTTP_USER_AGENT": "Mozilla/5.0 (Linux; Android 13) Mobile"}


class EmbudoTests(TestCase):
    def test_anota_pasos_una_vez_por_dia(self):
        self.client.get("/cuenta/entrar/?next=/avisos/", **UA)
        self.client.get("/cuenta/entrar/?next=/avisos/", **UA)
        self.client.get("/cuenta/crear-cuenta/", **UA)
        pasos = dict((c, n) for c, _, n in embudo_del_dia())
        self.assertEqual(pasos["pidio_cuenta"], 1)
        self.assertEqual(pasos["registro"], 1)
        self.assertEqual(pasos["paso2"], 0)

    def test_robots_no_cuentan(self):
        self.client.get("/cuenta/crear-cuenta/", HTTP_USER_AGENT="Googlebot/2.1")
        self.client.get("/cuenta/crear-cuenta/", HTTP_USER_AGENT="Mozilla/5.0 HeadlessChrome")
        self.assertEqual(PasoEmbudo.objects.count(), 0)


class EnlaceVideoTests(TestCase):
    """Percy 02-12-2026: cada video de la publicidad abre su sección y se sabe de qué red y video llegó."""

    def test_enlace_corto_redirige_con_campana(self):
        r = self.client.get("/w/chamba/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/avisos/?tipo=personal", r["Location"])
        self.assertIn("utm_source=whatsapp", r["Location"])
        self.assertIn("utm_campaign=maquinista", r["Location"])
        r = self.client.get("/f/taller/")
        self.assertIn("utm_source=facebook", r["Location"])

    def test_video_desconocido_va_a_portada(self):
        r = self.client.get("/w/loquesea/")
        self.assertTrue(r["Location"].startswith("/?"))

    def test_visita_anota_red_y_video(self):
        from sitio.models import VisitanteDia
        from django.core.cache import cache
        from sitio.visitas import resumen_del_dia
        cache.clear()
        self.client.get("/talleres/?utm_source=whatsapp&utm_medium=grupo&utm_campaign=clientes",
                        HTTP_USER_AGENT="Mozilla/5.0 (Linux; Android 13) Mobile")
        v = VisitanteDia.objects.get()
        self.assertEqual((v.origen, v.campana), ("whatsapp", "clientes"))
        self.assertEqual(resumen_del_dia()["por_video"], [["whatsapp", "clientes", 1]])
