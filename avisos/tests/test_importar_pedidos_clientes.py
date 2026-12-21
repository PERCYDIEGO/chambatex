import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from avisos.models import PedidoVisto


class ImportarPedidosClientesTelegramTest(TestCase):
    def test_nuevo_lead_avisa_en_telegram(self):
        fila = {
            "clave": "test-telegram-20261213",
            "fecha": "2026-12-13T21:44:00-05:00",
            "prendas": ["casacas"],
            "distrito": "San Juan de Lurigancho",
            "tel": "",
            "enlace": "",
            "facebook": "",
            "imagen": "",
        }
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "pedidos.json"
            archivo.write_text(json.dumps([fila], ensure_ascii=False), encoding="utf-8")
            with patch("avisos.management.commands.importar_pedidos_clientes.avisar_telegram") as aviso:
                call_command(
                    "importar_pedidos_clientes",
                    archivo=str(archivo),
                    dias=14,
                    max_fotos=0,
                )
                self.assertTrue(aviso.called)
                texto = aviso.call_args[0][0]
                self.assertIn("Nuevo lead de cliente", texto)
                self.assertIn("casacas", texto)
                self.assertIn("13/12/2026 21:44", texto)
        self.assertEqual(PedidoVisto.objects.count(), 1)