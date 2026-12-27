import unittest
from unittest.mock import Mock, patch

with patch("pathlib.Path.mkdir"):
    from publicidad import lanzar_publicidad


class GruposFacebookTest(unittest.TestCase):
    def test_convierte_ids_y_slugs_y_conserva_la_url_completa(self):
        casos = (
            ("facebook:123", "123", "https://www.facebook.com/groups/123"),
            ("123", "123", "https://www.facebook.com/groups/123"),
            ("grupo-prueba", "grupo-prueba", "https://www.facebook.com/groups/grupo-prueba"),
            ("https://www.facebook.com/groups/123/?ref=prueba", "123",
             "https://www.facebook.com/groups/123/?ref=prueba"),
        )
        for entrada, identificador, url in casos:
            with self.subTest(entrada=entrada):
                self.assertEqual(lanzar_publicidad.datos_grupo_fb(entrada), (identificador, url))

    def test_plan_usa_solo_los_grupos_pedidos_y_conserva_las_urls(self):
        publicar = Mock()
        publicar.hx_json.leer.return_value = {"grupos": [
            {"nombre": "Grupo por URL", "url": "https://www.facebook.com/groups/123"},
            {"nombre": "Grupo por ID", "id": "facebook:456"},
            {"nombre": "Otro grupo", "url": "https://www.facebook.com/groups/789"},
        ]}
        campana = {"id": "prueba"}
        url = "https://www.facebook.com/groups/123/?ref=prueba"

        plan = lanzar_publicidad.armar_plan_fb(
            publicar, campana, {}, [url, "facebook:456", "grupo-prueba", "123"])  # 123 = el mismo de la url

        self.assertEqual([(item["grupo"], item["url"]) for item in plan], [
            ("Grupo por URL", url),
            ("Grupo por ID", "https://www.facebook.com/groups/456"),
            ("grupo-prueba", "https://www.facebook.com/groups/grupo-prueba"),
        ])

    def test_sin_grupos_explicitos_usa_la_campana_original(self):
        publicar = Mock()
        campana = {"id": "prueba", "grupos_facebook": ["Grupo de campaña"]}
        cfg = {}

        plan = lanzar_publicidad.armar_plan_fb(publicar, campana, cfg, None)

        publicar.armar_plan.assert_called_once_with([campana], cfg, None)
        publicar.hx_json.leer.assert_not_called()
        self.assertIs(plan, publicar.armar_plan.return_value)
