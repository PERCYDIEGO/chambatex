"""Captura de «¿Qué eres?» en Mi ficha (servidor de prueba aislado). manage.py test tests.e2e_tipo_ficha"""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client

from cuentas.models import Usuario
from directorio.models import Perfil

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_tipo_ficha"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class TipoFichaNavegador(StaticLiveServerTestCase):
    def test_capturas(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        u = Usuario.objects.create_user("955111003", "Bordados Sol", rol="proveedor", celular_verificado=True)
        Perfil.objects.create(tipo="proveedor", nombre="Bordados Sol", dueno=u)
        c = Client(); c.force_login(u)
        with sync_playwright() as p:
            b = p.chromium.launch()
            for nombre, kw in (("escritorio_claro", {"viewport": {"width": 1440, "height": 900}}),
                               ("movil_oscuro", {"viewport": {"width": 390, "height": 844}, "color_scheme": "dark"})):
                ctx = b.new_context(**kw)
                ctx.add_init_script(SIN_TOUR)
                ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
                pg = ctx.new_page(); errores = []
                pg.on("pageerror", lambda e: errores.append(str(e)))
                pg.goto(f"{self.live_server_url}/mi-ficha/")
                self.assertTrue(pg.is_checked("#tipo-proveedor"))
                self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
                pg.locator("details.tipo-ficha-plegado summary").click()
                pg.locator("fieldset.que-haces").screenshot(path=str(CAP / f"{nombre}.png"))
                self.assertEqual(errores, [])
            b.close()
