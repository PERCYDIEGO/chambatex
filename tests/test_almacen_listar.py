from unittest import mock

from django.db import DatabaseError
from django.test import SimpleTestCase

from sitio import almacen_supabase as S


class ListarTests(SimpleTestCase):
    """28-12-2026: la lista de fotos sale de la base (solo nombres); la API queda de respaldo."""

    def listar(self, conexion):
        conexion.vendor = "postgresql"
        with mock.patch.object(S, "connection", conexion), mock.patch.object(S.transaction, "atomic"), \
                mock.patch.object(S.AlmacenSupabase, "_pedir") as api:
            api.return_value.__enter__.return_value.read.return_value = b'[{"id": "1", "name": "api.webp"}]'
            return S.AlmacenSupabase().listar("anuncios"), api.called

    def test_usa_la_base_y_no_la_api(self):
        c = mock.MagicMock()
        c.cursor.return_value.__enter__.return_value.fetchall.return_value = [("a.webp",), ("sub/b.webp",), ("",)]
        self.assertEqual(self.listar(c), (["a.webp"], False))

    def test_sin_permiso_vuelve_a_la_api(self):
        c = mock.MagicMock()
        c.cursor.return_value.__enter__.return_value.execute.side_effect = DatabaseError
        self.assertEqual(self.listar(c), (["api.webp"], True))
