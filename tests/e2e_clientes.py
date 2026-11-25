"""Pestaña «Clientes» en Buscar (celular oscuro y escritorio claro). manage.py test tests.e2e_clientes"""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache

from avisos import servicios
from avisos.models import Aviso
from cuentas.models import Usuario

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_clientes"


class ClientesNavegador(StaticLiveServerTestCase):
    def test_pestana_clientes(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        cache.clear()
        marca = Usuario.objects.create_user("955000162", "Marca Sol", rol="cliente", celular_verificado=True)
        servicios.publicar(marca, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Jersey, solo confección.")
        with sync_playwright() as p:
            b = p.chromium.launch()
            for nombre, vp, tema in (("escritorio_claro", {"width": 1440, "height": 900}, "light"),
                                     ("movil_oscuro", {"width": 390, "height": 844}, "dark")):
                pg = b.new_context(viewport=vp, color_scheme=tema).new_page(); errores = []
                pg.on("pageerror", lambda e: errores.append(str(e)))
                pg.goto(self.live_server_url + "/talleres/")
                tab = pg.locator("nav.tabs a", has_text="Clientes")
                self.assertEqual(tab.count(), 1)
                tab.scroll_into_view_if_needed()
                self.assertGreaterEqual(tab.bounding_box()["height"], 40)
                pg.locator("nav.tabs").screenshot(path=str(CAP / f"{nombre}_tabs.png"))
                tab.click(); pg.wait_for_load_state()
                self.assertIn("/avisos/?tipo=taller", pg.url)
                self.assertIn("Clientes que buscan taller", pg.locator("h1").inner_text())
                ancho = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                self.assertLessEqual(ancho, 0, "desborde horizontal")
                pg.screenshot(path=str(CAP / f"{nombre}_avisos.png"))
                self.assertEqual(errores, [])
            b.close()
