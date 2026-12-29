from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.template.loader import render_to_string

from directorio.models import Perfil


class FotosCaidas(StaticLiveServerTestCase):
    """Logo y portada caídos, en los dos órdenes: queda la tela denim con el personaje, nunca un cuadro vacío."""

    def test_logo_y_portada(self):
        from django.contrib.staticfiles import finders
        from playwright.sync_api import sync_playwright
        perfil = Perfil(tipo="taller", nombre="Taller Prueba", slug="taller-prueba", avatar="avatares/no.webp")
        avatar = render_to_string("includes/avatar.html", {"perfil": perfil})
        with sync_playwright() as p:
            b = p.chromium.launch()
            for primero in ("logo", "portada"):
                pg = b.new_page()
                pg.set_content(f'<div class="thumb den-portada den-foto"><img id="portada"><span class="thumb-av">{avatar}</span></div>')
                pg.evaluate("document.querySelector('.av img').id = 'logo'")
                pg.add_script_tag(path=finders.find("js/chambatex.js"))
                for foto in (primero, "portada" if primero == "logo" else "logo"):
                    pg.evaluate("id => { const i = document.getElementById(id); if (i) i.dispatchEvent(new Event('error')); }", foto)
                self.assertEqual(pg.locator(".den-foto, #logo, #portada").count(), 0, primero)
                self.assertGreater(pg.locator(".av.av-ilustrado svg").count(), 0, primero)
                pg.close()
            b.close()
