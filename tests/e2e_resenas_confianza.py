"""QA en navegador del flujo de reseñas confiables (capturas 1440 claro y 390 oscuro).
PYTHONPATH=.venv/Lib/site-packages python manage.py test tests.e2e_resenas_confianza"""
import os
from datetime import timedelta
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from chat.models import Propuesta
from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario
from directorio.models import Perfil, Zona
from resenas import servicios as res_srv
from resenas.models import Resena

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
CAP = Path(__file__).resolve().parents[1] / "datos" / "capturas" / "e2e_resenas_confianza"
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'


class ResenasConfiablesNavegador(StaticLiveServerTestCase):
    def _ctx(self, b, usuario, vp, tema):
        c = Client(); c.force_login(usuario)
        ctx = b.new_context(viewport=vp, color_scheme=tema)
        ctx.add_init_script(SIN_TOUR)
        ctx.add_cookies([{"name": "sessionid", "value": c.cookies["sessionid"].value, "url": self.live_server_url}])
        pg = ctx.new_page(); pg.errores = []; pg.consola = []; pg.fallos = []
        pg.on("pageerror", lambda e: pg.errores.append(str(e)))
        pg.on("console", lambda m: pg.consola.append(m.text) if m.type == "error" else None)
        pg.on("requestfailed", lambda r: pg.fallos.append(r.url))
        pg.on("dialog", lambda d: d.accept())
        return pg

    def _sin_desborde(self, pg):
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"), 0, pg.url)

    def test_recordatorio_resena_y_sello(self):
        from playwright.sync_api import sync_playwright
        CAP.mkdir(parents=True, exist_ok=True)
        zona, _ = Zona.objects.get_or_create(slug="gamarra", defaults={"nombre": "Gamarra", "activo": True})
        for nombre, vp, tema, sufijo in (("escritorio_claro", {"width": 1440, "height": 900}, "light", "1"),
                                         ("movil_oscuro", {"width": 390, "height": 844}, "dark", "2")):
            cache.clear()
            dueno = Usuario.objects.create_user(f"9830000{sufijo}1", "Taller Sur", rol="taller", celular_verificado=True)
            cliente = Usuario.objects.create_user(f"9830000{sufijo}2", "Marca Norte", rol="cliente", celular_verificado=True)
            perfil = Perfil.objects.create(tipo="taller", nombre=f"Confecciones Sur {sufijo}", dueno=dueno,
                                           zona=zona, da_servicio=True)
            conv, _, _ = obtener_o_crear_directa(dueno, cliente, perfil=perfil)
            prop = Propuesta.objects.create(conversacion=conv, autor=dueno, que="200 polos", estado=Propuesta.Estado.ACEPTADA,
                                            respondida_por=cliente, respondida=timezone.now(),
                                            fecha_entrega=timezone.localdate() - timedelta(days=3))
            rec = res_srv.programar_recordatorio(prop)
            rec.programado_para = timezone.now() - timedelta(hours=1)
            rec.save(update_fields=["programado_para"])
            self.assertEqual(res_srv.enviar_recordatorios(), 1)

            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = self._ctx(b, cliente, vp, tema)
                pg.goto(self.live_server_url + "/avisos/")
                self.assertIn("esperando tu reseña", pg.content())
                self._sin_desborde(pg)
                pg.screenshot(path=str(CAP / f"{nombre}_1_aviso.png"), full_page=True)

                pg.goto(self.live_server_url + "/chat/tratos/")
                self.assertIn("Calificar y reseñar", pg.content())
                self.assertIn("Esperando tu reseña", pg.content())
                self._sin_desborde(pg)
                pg.screenshot(path=str(CAP / f"{nombre}_2_tratos.png"), full_page=True)

                cta = pg.locator("a:has-text('Calificar y reseñar')").first
                cta.focus()
                self.assertIn("Calificar y reseñar", pg.evaluate("document.activeElement.textContent"))
                self.assertGreaterEqual(cta.bounding_box()["height"], 44)
                self.assertNotIn("Cierra el círculo", pg.content())
                cta.click()
                pg.wait_for_load_state()
                self.assertIn("/resena/", pg.url)
                self.assertEqual(pg.input_value("#id_relacion"), "Les mandé a confeccionar")
                self._sin_desborde(pg)
                pg.screenshot(path=str(CAP / f"{nombre}_3_formulario.png"), full_page=True)

                for campo in ("p1", "p2", "p3", "p4"):
                    pg.check(f"#{campo}-5")
                pg.fill("#id_texto", "Nos entregaron los 200 polos en la fecha acordada y el acabado quedó parejo.")
                pg.locator("button:has-text('Publicar reseña')").click()
                pg.wait_for_load_state()
                self.assertIn("Trato en ChambaTex", pg.content())
                self.assertTrue(Resena.objects.get(perfil=perfil, autor=cliente).con_trato)
                self._sin_desborde(pg)
                pg.screenshot(path=str(CAP / f"{nombre}_4_guardada.png"), full_page=True)

                pg.goto(self.live_server_url + "/avisos/")
                self.assertNotIn("esperando tu reseña", pg.content())

                for i in (3, 4):
                    u = Usuario.objects.create_user(f"9830000{sufijo}{i}", f"Cliente {i}", rol="cliente", celular_verificado=True)
                    Resena.objects.create(perfil=perfil, autor=u, relacion="Les mandé a confeccionar",
                                          p1=5, p2=5, p3=5, p4=5, texto="Trabajamos juntos y todo salió bien.", con_trato=True)
                res_srv.recalcular(perfil.pk)
                pg.goto(self.live_server_url + perfil.get_absolute_url())
                self.assertIn("Muy recomendado", pg.content())
                self.assertIn("Trato en ChambaTex", pg.content())
                self._sin_desborde(pg)
                pg.screenshot(path=str(CAP / f"{nombre}_5_ficha.png"), full_page=True)
                self.assertEqual(pg.errores, [])
                self.assertEqual(pg.consola, [])
                self.assertEqual(pg.fallos, [])
                b.close()
