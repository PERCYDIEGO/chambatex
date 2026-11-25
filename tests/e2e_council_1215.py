"""QA en navegador de los arreglos del council de las 12:15 (servidor aislado). manage.py test tests.e2e_council_1215"""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client

from cuentas.models import Usuario
from directorio.models import Perfil

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_council_1215"


class Council1215Navegador(StaticLiveServerTestCase):
    def test_paginas(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        nuevo = Usuario.objects.create_user("955222001", "Usuario 2001", celular_verificado=True)
        dueno = Usuario.objects.create_user("955222002", "Confecciones Sol", rol="taller", celular_verificado=True)
        for i in range(3):
            Perfil.objects.create(tipo="taller", nombre=f"Taller {i}", dueno=dueno if i == 0 else None)
        rutas = [("bienvenida", nuevo, "/cuenta/bienvenida/"), ("talleres", None, "/talleres/"), ("mi_ficha", dueno, "/mi-ficha/")]
        with sync_playwright() as p:
            b = p.chromium.launch()
            for vista, kw in (("escritorio", {"viewport": {"width": 1440, "height": 900}}),
                              ("movil_oscuro", {"viewport": {"width": 390, "height": 844}, "color_scheme": "dark"})):
                for nombre, usuario, ruta in rutas:
                    ctx = b.new_context(**kw)
                    if usuario:
                        c = Client(); c.force_login(usuario)
                        ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
                    pg = ctx.new_page(); errores = []
                    pg.on("pageerror", lambda e: errores.append(str(e)))
                    r = pg.goto(self.live_server_url + ruta)
                    self.assertEqual(r.status, 200, ruta)
                    if nombre == "bienvenida":
                        self.assertEqual(pg.locator("input[name=rol]:checked").count(), 0, "no debe venir una opción marcada")
                    self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"desborde {ruta}")
                    pg.screenshot(path=str(CAP / f"{nombre}_{vista}.png"), full_page=False)
                    self.assertEqual(errores, [], ruta)
                    ctx.close()
            b.close()
