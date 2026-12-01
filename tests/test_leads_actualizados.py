"""Percy 28-11-2026: arriba a la izquierda, la fecha y hora de la última actualización de los leads."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from sitio.context import leads_actualizados
from sitio.models import Actualizacion


class LeadsActualizadosTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_sin_cargas_no_se_muestra(self):
        self.assertIsNone(leads_actualizados())
        self.assertNotIn("leads-al-dia", self.client.get("/").content.decode())

    def test_muestra_la_ultima_carga_correcta(self):
        hoy = timezone.localtime().replace(hour=13, minute=5, second=0, microsecond=0)
        Actualizacion.objects.create(estado=Actualizacion.Estado.OK, origen=Actualizacion.Origen.AUTO,
                                     inicio=hoy - timedelta(days=2), fin=hoy - timedelta(days=2))
        Actualizacion.objects.create(estado=Actualizacion.Estado.OK, origen=Actualizacion.Origen.AUTO, inicio=hoy, fin=hoy)
        Actualizacion.objects.create(estado=Actualizacion.Estado.ERROR, origen=Actualizacion.Origen.AUTO,
                                     inicio=hoy + timedelta(minutes=30), fin=hoy + timedelta(minutes=30))  # con error: no cuenta
        d = leads_actualizados()
        self.assertEqual((d["txt"], d["corto"]), ("hoy a la 1:05 p. m.", "hoy 1:05 p. m."))
        html = self.client.get("/").content.decode()
        self.assertIn('class="leads-al-dia"', html)
        self.assertIn("Datos actualizados <time", html)
        self.assertIn("hoy a la 1:05 p. m.", html)

    def test_ayer_y_otro_dia(self):
        base = timezone.localtime().replace(hour=9, minute=30, second=0, microsecond=0)
        Actualizacion.objects.create(estado=Actualizacion.Estado.OK, inicio=base - timedelta(days=1), fin=base - timedelta(days=1))
        self.assertEqual(leads_actualizados()["corto"], "ayer 9:30 a. m.")
        cache.clear()
        Actualizacion.objects.all().update(fin=base - timedelta(days=5))
        d = leads_actualizados()
        self.assertTrue(d["txt"].startswith("el ") and d["txt"].endswith("a las 9:30 a. m."))
        self.assertFalse(d["corto"].startswith("el "))
