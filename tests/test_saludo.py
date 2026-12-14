"""Percy 13-12-2026: saludo al entrar con el diseño de la portada (templates/includes/saludo.html)."""
from django.test import TestCase
from django.core.cache import cache

from cuentas.models import Usuario


class SaludoTest(TestCase):
    CLAVE = "Prueba-9431x"

    def entrar(self, nombre="Pedro Ramos", rol="maquinista", sig="/"):
        cache.clear()
        self.client.logout()
        Usuario.objects.filter(celular="955000901").delete()
        u = Usuario(celular="955000901", nombre=nombre, rol=rol)
        u.set_password(self.CLAVE)
        u.save()
        r = self.client.post("/cuenta/entrar/", {"celular": u.celular, "clave": self.CLAVE, "next": sig}, follow=True)
        self.assertEqual(r.status_code, 200)
        return r.content.decode()

    def test_sale_una_vez_y_no_como_toast(self):
        h = self.entrar()
        self.assertEqual(h.count("data-saludo>"), 1)
        self.assertIn("¡Hola, <em>Pedro</em>", h)
        self.assertNotIn('class="toast toast-', h)
        self.assertNotIn("data-saludo>", self.client.get("/").content.decode())

    def test_negocio_con_nombre_completo_y_escapado(self):
        self.assertIn("<em>Confecciones Rosa</em>", self.entrar("Confecciones Rosa", "taller"))
        self.assertIn("<em>&lt;b&gt;x&lt;/b&gt;</em>", self.entrar("<b>x</b>", "taller"))

    def test_cada_rol_tiene_dos_botones_que_abren(self):
        import html
        import re
        for rol in Usuario.Rol.values:
            h = self.entrar(rol=rol)
            acc = h[h.index('class="den-saludo-acc"'):]
            enlaces = re.findall(r'href="([^"]+)"', acc[:acc.index("</div>")])
            self.assertEqual(len(enlaces), 2, rol)
            for e in enlaces:
                self.assertEqual(self.client.get(html.unescape(e), follow=True).status_code, 200, (rol, e))

    def test_en_otra_pagina_solo_saluda(self):
        h = self.entrar(sig="/avisos/")
        self.assertIn("den-saludo-mini", h)
        self.assertNotIn("den-saludo-acc", h)

    def test_sin_nombre_no_saluda(self):
        h = self.entrar("Usuario 901")
        self.assertNotIn("data-saludo>", h)
        self.assertIn("Cuéntanos quién eres", h)
