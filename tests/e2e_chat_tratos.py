"""Chat Fase A+B en navegador: aviso → Mensaje → pregunta rápida → propuesta → acepta → Mis tratos.
PYTHONPATH=.venv/Lib/site-packages python manage.py test tests.e2e_chat_tratos"""
import os
from datetime import timedelta
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from avisos import servicios as avisos_srv
from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.models import Perfil

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_chat_tratos"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class ChatTratosNavegador(StaticLiveServerTestCase):
    def _ctx(self, b, usuario, vp, tema):
        c = Client(); c.force_login(usuario)
        ctx = b.new_context(viewport=vp, color_scheme=tema)
        ctx.add_init_script(SIN_TOUR)
        ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
        pg = ctx.new_page(); pg.errores = []
        pg.on("pageerror", lambda e: pg.errores.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        return pg

    def _sin_desborde(self, pg):
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"), 0, pg.url)

    def test_flujo_completo(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        for nombre, vp, tema in (("escritorio_claro", {"width": 1440, "height": 900}, "light"),
                                 ("movil_oscuro", {"width": 390, "height": 844}, "dark")):
            cache.clear()
            sufijo = "1" if tema == "light" else "2"
            marca = Usuario.objects.create_user(f"95500028{sufijo}", "Marca Sol", rol="cliente", celular_verificado=True, password="x-clave-larga-1")
            taller = Usuario.objects.create_user(f"95500029{sufijo}", "Taller Luz", rol="taller", celular_verificado=True, password="x-clave-larga-1")
            Perfil.objects.create(tipo="taller", nombre=f"Confecciones Luz {sufijo}", dueno=taller, da_servicio=True)
            aviso = avisos_srv.publicar(marca, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Jersey.")
            with sync_playwright() as p:
                b = p.chromium.launch()
                pt = self._ctx(b, taller, vp, tema)
                pt.goto(self.live_server_url + "/avisos/?tipo=taller")
                pt.locator(f"form[action$='/chat/iniciar/aviso/{aviso.pk}/'] button").click(); pt.wait_for_load_state()
                self.assertIn("/chat/", pt.url)
                pt.screenshot(path=str(CAP / f"{nombre}_1_vacio.png"), full_page=True)
                pt.locator("[data-rapida]").first.click()
                self.assertIn("¿Qué prenda", pt.input_value("#id_texto"))
                pt.click("#chat-enviar"); pt.wait_for_selector(".chat-msg.propio")
                # propuesta
                pt.click("#panel-propuesta > summary")
                pt.fill("#id_que", "300 polos jersey"); pt.fill("#id_cantidad", "300"); pt.fill("#id_precio_unitario", "8.5")
                pt.fill("#id_fecha_entrega", (timezone.localdate() + timedelta(days=10)).isoformat())
                pt.fill("#id_adelanto", "500")
                pt.locator("#panel-propuesta button[type=submit]").click(); pt.wait_for_load_state()
                self.assertEqual(pt.locator(".chat-prop.prop-pendiente").count(), 1)
                self._sin_desborde(pt)
                pt.screenshot(path=str(CAP / f"{nombre}_2_propuesta.png"), full_page=True)
                # la marca ve el contador, abre y acepta
                pm = self._ctx(b, marca, vp, tema)
                pm.goto(self.live_server_url + "/avisos/")
                self.assertEqual(pm.locator(".contador").first.inner_text().strip(), "1")
                pm.screenshot(path=str(CAP / f"{nombre}_3_contador.png"))
                pm.goto(self.live_server_url + "/chat/")
                pm.locator(".chat-item").first.click(); pm.wait_for_load_state()
                self.assertIn("S/ 2,550.00", pm.content())
                pm.locator("button[value=aceptar]").click(); pm.wait_for_load_state()
                self.assertEqual(pm.locator(".chat-prop.prop-aceptada").count(), 1)
                self._sin_desborde(pm)
                pm.screenshot(path=str(CAP / f"{nombre}_4_aceptada.png"), full_page=True)
                # el taller recibe el cambio por sondeo sin recargar
                pt.wait_for_selector(".chat-prop.prop-aceptada", timeout=12000)
                pm.goto(self.live_server_url + "/chat/tratos/")
                self.assertIn("300 polos", pm.content()); self._sin_desborde(pm)
                pm.screenshot(path=str(CAP / f"{nombre}_5_tratos.png"), full_page=True)
                self.assertEqual(pt.errores + pm.errores, [])
                b.close()
