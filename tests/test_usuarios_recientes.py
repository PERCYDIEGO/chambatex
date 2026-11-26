import json
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from cuentas.models import Usuario


class UsuariosRecientesTests(TestCase):
    def test_devuelve_ultimas_cuentas_sin_celular_completo(self):
        ana = Usuario.objects.create_user("987654321", "Ana", rol="taller")
        detalle = Usuario.objects.create_user("987654322", "Beto", rol="cliente",
                                              celular_verificado=True, is_staff=True)
        salida = StringIO()
        call_command("usuarios_recientes", "--limit", "2", stdout=salida)
        crudo = salida.getvalue()
        dato = json.loads(crudo)
        self.assertEqual(dato["total"], 2)
        self.assertEqual([u["id"] for u in dato["usuarios"]], [detalle.pk, ana.pk])
        self.assertEqual(dato["usuarios"][0]["celular"], "9···322")
        self.assertTrue(dato["usuarios"][0]["verificado"])
        self.assertTrue(dato["usuarios"][0]["equipo"])
        self.assertNotIn("987654321", crudo)
        self.assertNotIn("987654322", crudo)
