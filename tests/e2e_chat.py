"""QA del chat en navegador real con servidor y BD de prueba aislados (no usa :8100).

    .venv\\Scripts\\python.exe manage.py test tests.e2e_chat
Capturas en datos\\capturas\\e2e_chat\\.
"""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase

from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_chat"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class ChatNavegador(StaticLiveServerTestCase):
    def test_dos_personas_conversan(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
        beto = Usuario.objects.create_user("912345678", "Beto Maquinista", rol="maquinista", celular_verificado=True)
        conv, _, _ = obtener_o_crear_directa(ana, beto)
        url = f"{self.live_server_url}/chat/{conv.pk}/"

        def contexto(b, usuario, **kw):
            from django.test import Client
            c = Client(); c.force_login(usuario)
            ctx = b.new_context(**kw)
            ctx.add_init_script(SIN_TOUR)
            ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
            return ctx

        with sync_playwright() as p:
            b = p.chromium.launch()
            errores = []
            pa = contexto(b, ana, viewport={"width": 1440, "height": 900}).new_page()
            pb = contexto(b, beto, viewport={"width": 390, "height": 844}, color_scheme="dark").new_page()
            for pg in (pa, pb):
                pg.on("pageerror", lambda e: errores.append(str(e)))
                pg.goto(url)
                self.assertIn("Aún no hay mensajes", pg.content())
            pa.fill("#chat-form textarea", "Hola Beto, ¿puedes 300 polos?")
            pa.keyboard.press("Enter")  # Enter envía sin recargar
            pa.wait_for_selector(".chat-msg.propio")
            self.assertEqual(pa.input_value("#chat-form textarea"), "")
            pb.wait_for_selector(".chat-msg:not(.propio)", timeout=8000)  # llega por sondeo (sin Supabase en local)
            self.assertIn("Ana", pb.inner_text(".chat-msg .chat-meta"))
            pb.fill("#chat-form textarea", "Sí, mañana empiezo")
            pb.click("#chat-enviar")
            pa.wait_for_selector("text=Sí, mañana empiezo", timeout=8000)
            pa.click("#chat-enviar")  # vacío → error junto al campo, se borra al escribir
            pa.wait_for_selector("#chat-error:not([hidden])")
            self.assertEqual(pa.get_attribute("#id_texto", "aria-invalid"), "true")
            pa.screenshot(path=str(CAP / "escritorio_error.png"), full_page=True)
            pa.type("#id_texto", "x")
            pa.wait_for_selector("#chat-error[hidden]", state="attached")
            pa.fill("#id_texto", "")
            pb.on("dialog", lambda d: d.accept())
            pb.click(".chat-reportar")  # confirmación + fetch, sin recargar
            pb.wait_for_selector("text=Reportado")
            desborde = pb.evaluate("document.documentElement.scrollWidth > innerWidth")
            pa.screenshot(path=str(CAP / "escritorio_claro.png"), full_page=True)
            pb.screenshot(path=str(CAP / "movil_oscuro.png"), full_page=True)
            b.close()
        self.assertFalse(desborde, "desborde horizontal en móvil")
        self.assertEqual(errores, [])


def _nube():
    ruta = Path(__file__).resolve().parents[1] / ".env.nube"
    if not ruta.exists():
        return {}
    d = dict(l.strip().split("=", 1) for l in ruta.read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#"))
    return {"SUPABASE_URL": d.get("SUPABASE_URL", ""), "SUPABASE_ANON_KEY": d.get("SUPABASE_ANON_KEY", ""),
            "SUPABASE_SERVICE_KEY": d.get("PROD_SUPABASE_SERVICE_KEY", "")}


class ChatRealtimeNube(StaticLiveServerTestCase):
    """Usa el Realtime real de Supabase (solo Broadcast; no toca tablas). Se salta si no hay .env.nube."""

    def test_mensaje_llega_en_vivo(self):
        from django.test import override_settings
        from playwright.sync_api import sync_playwright
        nube = _nube()
        if os.environ.get("E2E_REALTIME") != "1" or not all(nube.values()):
            self.skipTest("Realtime real solo con E2E_REALTIME=1")
        with override_settings(**nube):
            ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
            beto = Usuario.objects.create_user("912345678", "Beto Maquinista", rol="maquinista", celular_verificado=True)
            conv, _, _ = obtener_o_crear_directa(ana, beto)
            url = f"{self.live_server_url}/chat/{conv.pk}/"
            from django.test import Client
            with sync_playwright() as p:
                b = p.chromium.launch()
                pags = []
                for u in (ana, beto):
                    c = Client(); c.force_login(u)
                    ctx = b.new_context(); ctx.add_init_script(SIN_TOUR); ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
                    pg = ctx.new_page()
                    with pg.expect_response(lambda r: "/chat/realtime/token/" in r.url, timeout=20000) as resp:
                        pg.goto(url)
                    self.assertEqual(resp.value.status, 200)
                    pg.wait_for_timeout(3000)  # suscripción a Supabase
                    pags.append(pg)
                pa, pb = pags
                sondeos = []
                pb.on("request", lambda r: sondeos.append(r.url) if "?desde=" in r.url else None)
                pb.wait_for_timeout(6000)
                self.assertEqual(sondeos, [], "el sondeo de 5 s sigue activo: Realtime no se suscribió")
                pa.fill("#id_texto", "¿Llega en vivo?")
                t0 = pa.evaluate("Date.now()")
                pa.click("#chat-enviar")
                pb.wait_for_selector("text=¿Llega en vivo?", timeout=4500)
                print("REALTIME_OK ms=", pb.evaluate("Date.now()") - t0)
                b.close()
