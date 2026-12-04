import json
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from cuentas.models import Usuario


class ClaveTemporalComandoTests(TestCase):
    """Percy 02-12-2026: /clave del bot genera una contraseña temporal y al entrar pide crear la suya."""

    def correr(self, *args):
        out = StringIO()
        call_command("clave_temporal", *args, stdout=out)
        return json.loads(out.getvalue())

    def test_genera_y_obliga_a_cambiar(self):
        u = Usuario.objects.create_user("987650021", "Rosa", password="Vieja12345")
        d = self.correr("buscar", "987650021")
        self.assertTrue(d["encontrado"])
        self.assertNotIn("987650021", json.dumps(d))  # no se muestra el celular completo
        d = self.correr("generar", "987650021", "--id", str(u.pk))
        u.refresh_from_db()
        self.assertTrue(u.check_password(d["temporal"]))
        self.assertTrue(u.debe_cambiar_clave)
        r = self.client.post("/cuenta/entrar/", {"celular": "987650021", "clave": d["temporal"]})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/clave/", r["Location"])

    def test_no_encontrado(self):
        self.assertFalse(self.correr("buscar", "987650099")["encontrado"])
