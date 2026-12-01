"""Pedidos de clientes con plan (Percy 25-11-2026 «corrige todo») en el navegador.
PYTHONPATH=.venv/Lib/site-packages python manage.py test tests.e2e_monetizacion"""
import os
from datetime import timedelta
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from avisos.models import PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Zona

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_monetizacion"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class MonetizacionNavegador(StaticLiveServerTestCase):
    def _sesion(self, u):
        c = Client()
        c.force_login(u)
        return c.cookies["sessionid"].value

    def test_pedidos_segun_plan(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        cache.clear()
        g, _ = Zona.objects.get_or_create(nombre="Gamarra")
        pedidos = [PedidoVisto.objects.create(ref=f"e{i}", prendas=pr, cantidad=c, zona=g, whatsapp=f"98765432{i}",
                                              enlace=f"https://www.facebook.com/groups/1/posts/{i}/",
                                              publicado=timezone.now() - timedelta(hours=2 + i))
                   for i, (pr, c) in enumerate([("polos", 300), ("casacas", 1200), ("jeans", None)])]
        taller = Usuario.objects.create_user("955700001", "Taller Prueba", rol="taller", celular_verificado=True)
        usado = Usuario.objects.create_user("955700002", "Taller Usado", rol="taller", celular_verificado=True)
        PedidoContacto.objects.create(pedido=pedidos[0], usuario=usado)
        maquinista = Usuario.objects.create_user("955700003", "Maqui", rol="maquinista", celular_verificado=True)
        from directorio.models import Perfil
        for u in (taller, usado):
            Perfil.objects.create(tipo="taller", nombre=u.nombre, dueno=u, descripcion="Confecciono polos")
        PedidoVisto.objects.filter(pk=pedidos[2].pk).update(publicado=timezone.now() - timedelta(hours=60))  # sin respuesta
        casos = (("taller_gratis", taller, "3 clientes por semana"), ("taller_usado", usado, "Escríbele con el plan Ilimitado"),
                 ("maquinista", maquinista, "Ver talleres que buscan personal"))
        with sync_playwright() as p:
            b = p.chromium.launch()
            for nombre, vp, tema in (("escritorio_claro", {"width": 1440, "height": 900}, "light"),
                                     ("movil_oscuro", {"width": 390, "height": 844}, "dark")):
                for caso, u, texto in casos:
                    ctx = b.new_context(viewport=vp, color_scheme=tema)
                    ctx.add_init_script(SIN_TOUR)
                    ctx.add_cookies([{"name": "sessionid", "value": self._sesion(u), "url": self.live_server_url}])
                    pg = ctx.new_page(); errores = []
                    pg.on("pageerror", lambda e: errores.append(str(e)))
                    pg.goto(self.live_server_url + "/avisos/?tipo=taller"); pg.wait_for_load_state("networkidle")
                    sec = pg.locator("section.pedidos")
                    self.assertIn(texto, sec.inner_text(), caso)
                    # nada se sale de la pantalla en el celular
                    ancho = pg.evaluate("document.documentElement.scrollWidth")
                    self.assertLessEqual(ancho, vp["width"] + 1, f"{caso} {nombre}: desborde horizontal")
                    sec.screenshot(path=str(CAP / f"{nombre}_{caso}.png"))
                    self.assertEqual(errores, [], caso)
                    ctx.close()
            b.close()
