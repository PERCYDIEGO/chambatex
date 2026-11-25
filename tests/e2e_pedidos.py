"""Pedidos de clientes (resumen anónimo) en el navegador. PYTHONPATH=.venv/Lib/site-packages python manage.py test tests.e2e_pedidos"""
import os
from datetime import timedelta
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.utils import timezone

from avisos.models import PedidoVisto
from directorio.models import Zona

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_pedidos"


class PedidosNavegador(StaticLiveServerTestCase):
    def test_pedidos(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        cache.clear()
        g, _ = Zona.objects.get_or_create(nombre="Gamarra")
        s, _ = Zona.objects.get_or_create(nombre="San Juan de Lurigancho")
        datos = [("polos", 300, g, 2), ("shorts, polos", None, s, 5), ("vestidos", None, None, 26), ("pantalones, jeans", 500, g, 50),
                 ("bebé/niños", None, None, 80), ("casacas", 1200, s, 120), ("polos", None, g, 140)]
        for i, (pr, c, z, h) in enumerate(datos):
            PedidoVisto.objects.create(ref=f"r{i}", prendas=pr, cantidad=c, zona=z, publicado=timezone.now() - timedelta(hours=h),
                                       whatsapp="98765432" + str(i) if i % 3 else "", enlace=f"https://www.facebook.com/groups/1/posts/{i}/" if i % 2 else "")
        with sync_playwright() as p:
            b = p.chromium.launch()
            for nombre, vp, tema in (("escritorio_claro", {"width": 1440, "height": 900}, "light"),
                                     ("movil_oscuro", {"width": 390, "height": 844}, "dark")):
                pg = b.new_context(viewport=vp, color_scheme=tema).new_page(); errores = []
                pg.on("pageerror", lambda e: errores.append(str(e)))
                pg.on("console", lambda m: m.type == "error" and errores.append(m.text))
                for ruta, archivo in (("/avisos/?tipo=taller", "clientes"), ("/talleres/", "talleres")):
                    pg.goto(self.live_server_url + ruta); pg.wait_for_load_state("networkidle")
                    sec = pg.locator("section.pedidos")
                    self.assertEqual(sec.count(), 1, ruta)
                    self.assertIn("5 clientes", sec.inner_text())
                    ancho = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                    self.assertLessEqual(ancho, 0, f"desborde en {ruta}")
                    for i in range(sec.locator(".pedidos-cta .btn").count()):
                        self.assertGreaterEqual(sec.locator(".pedidos-cta .btn").nth(i).bounding_box()["height"], 44)
                    self.assertNotIn("98765", pg.content())  # el número nunca va en el HTML
                    sec.scroll_into_view_if_needed()
                    pg.screenshot(path=str(CAP / f"{nombre}_{archivo}.png"), full_page=True)
                self.assertEqual(errores, [], errores)
            b.close()
