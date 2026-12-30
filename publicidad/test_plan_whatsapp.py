"""El plan de WhatsApp usa los datos completos del grupo (28-12-2026: pasaba solo el nombre y ninguna tanda salía)."""
import unittest
from unittest import mock

import whatsapp_publicar


class PlanWhatsAppTest(unittest.TestCase):
    def test_grupo_con_enlace_y_grupo_solo_con_nombre(self):
        codigo = "ABCDEFGHIJKLMNOPQRSTUV"
        grupos = [{"nombre": "Con enlace", "url": f"https://chat.whatsapp.com/{codigo}"}, {"nombre": "Solo nombre"}]
        with mock.patch.object(whatsapp_publicar, "cargar_grupos", return_value=grupos):
            plan = whatsapp_publicar.armar_plan([{"id": "x"}], {})
            uno = whatsapp_publicar.armar_plan([{"id": "x"}], {}, {"Solo nombre"})
        self.assertEqual([(i["clave"], i["codigo"]) for i in plan], [(codigo, codigo), ("Solo nombre", "")])
        self.assertEqual([i["grupo"] for i in uno], ["Solo nombre"])


if __name__ == "__main__":
    unittest.main()
