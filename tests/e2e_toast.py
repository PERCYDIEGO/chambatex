"""El aviso flotante no debe tapar el botón del formulario (celular). manage.py test tests.e2e_toast"""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client

from cuentas.models import Usuario
from directorio.models import Zona

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_toast"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class ToastNavegador(StaticLiveServerTestCase):
    def test_aviso_se_quita_al_usar_el_formulario(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        u = Usuario.objects.create_user("955333001", "Usuario 3001", celular_verificado=True)
        c = Client(); c.force_login(u)
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark")
            ctx.add_init_script(SIN_TOUR)
            ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
            pg = ctx.new_page(); errores = []
            pg.on("pageerror", lambda e: errores.append(str(e)))
            pg.goto(self.live_server_url + "/cuenta/bienvenida/")
            pg.check("input[name=rol][value=cliente]", force=True); pg.fill("input[name=nombre]", "Marca Sol")
            pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state()
            self.assertIn("/cuenta/empecemos/", pg.url)
            self.assertEqual(pg.locator(".toast").count(), 1, "debe aparecer el aviso «Listo…»")
            pg.click("input[name=titulo]")
            self.assertEqual(pg.locator(".toast").count(), 0, "el aviso debe quitarse al empezar a escribir")
            pg.fill("input[name=titulo]", "Busco taller para 300 polos")
            pg.select_option("select[name=zona]", index=1)
            pg.fill("textarea[name=detalle]", "Polos jersey, solo confección.")
            boton = pg.locator("main form button[type=submit]").last
            boton.scroll_into_view_if_needed()
            pg.screenshot(path=str(CAP / "movil_oscuro.png"))
            boton.click(); pg.wait_for_load_state()
            self.assertIn("nuevo=1", pg.url)
            self.assertEqual(errores, [])
            b.close()
