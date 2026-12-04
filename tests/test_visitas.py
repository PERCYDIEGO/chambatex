"""Visitantes distintos por día, sin guardar IP y sin contar al equipo (01-12-2026)."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from sitio.models import VisitanteDia
from sitio.visitas import resumen_del_dia

CHROME = "Mozilla/5.0 (Linux; Android 14) Chrome/120 Mobile"
FIREFOX = "Mozilla/5.0 (Windows NT 10.0) Firefox/121"


class VisitasTests(TestCase):
    def setUp(self):
        cache.clear()

    def visitar(self, ruta="/", ip="200.1.1.1", ua=CHROME, **extra):
        return self.client.get(ruta, REMOTE_ADDR=ip, HTTP_USER_AGENT=ua, **extra)

    def test_un_visitante_por_dia_aunque_recargue(self):
        self.visitar()
        self.visitar()
        self.visitar("/talleres/")
        self.assertEqual(resumen_del_dia()["visitantes"], 1)

    def test_ip_o_navegador_distinto_es_otra_persona(self):
        self.visitar(ip="200.1.1.1")
        self.visitar(ip="200.2.2.2")
        self.visitar(ip="200.1.1.1", ua=FIREFOX)
        self.assertEqual(resumen_del_dia()["visitantes"], 3)

    def test_no_guarda_la_ip(self):
        self.visitar(ip="200.9.9.9")
        fila = VisitanteDia.objects.get()
        self.assertNotIn("200.9.9.9", f"{fila.huella}{fila.red}{fila.pagina}")

    def test_robots_y_admin_no_cuentan(self):
        self.visitar(ua="Googlebot/2.1")
        self.visitar(ua="facebookexternalhit/1.1")
        self.visitar(ua="Mozilla/5.0 (Windows NT; Windows NT 10.0; es-PE) WindowsPowerShell/5.1.26100")
        self.visitar(ua="Mozilla/5.0 HeadlessChrome/120")
        self.visitar("/admin/login/")
        self.visitar(HTTP_SEC_PURPOSE="prefetch")
        self.assertEqual(VisitanteDia.objects.count(), 0)

    def test_el_equipo_y_su_conexion_no_cuentan(self):
        self.visitar(ip="190.5.5.5", ua=FIREFOX)  # Percy entra sin sesión desde su PC
        staff = get_user_model().objects.create_user(celular="999888777", password="clave-larga-123",
                                                     nombre="Percy", is_staff=True)
        self.client.force_login(staff)
        self.visitar(ip="190.5.5.5")                # luego desde el celular, con su cuenta, misma conexión
        self.client.logout()
        self.visitar(ip="201.7.7.7")                # un visitante real
        datos = resumen_del_dia()
        self.assertEqual(datos["visitantes"], 1)
        self.assertEqual(datos["excluidos_equipo"], 2)

    def test_cookie_de_equipo_sigue_tras_cerrar_sesion(self):
        staff = get_user_model().objects.create_user(celular="999888776", password="clave-larga-123",
                                                     nombre="Percy", is_staff=True)
        self.client.force_login(staff)
        self.visitar(ip="190.1.1.1")
        self.assertIn("ct_equipo", self.client.cookies)
        galleta = self.client.cookies["ct_equipo"].value
        self.client.logout()  # el cliente de pruebas borra TODAS las cookies; un navegador no
        self.client.cookies["ct_equipo"] = galleta
        self.visitar(ip="10.0.0.1", ua=FIREFOX)    # otro día/otra red, mismo navegador con la cookie
        self.assertEqual(resumen_del_dia()["visitantes"], 0)

    def test_origen_desde_facebook_y_whatsapp(self):
        self.visitar(ip="200.1.1.1", HTTP_REFERER="https://l.facebook.com/l.php?u=x")
        self.visitar(ip="200.2.2.2", HTTP_REFERER="https://wa.me/51999")
        self.visitar("/?utm_source=tiktok", ip="200.3.3.3")
        self.assertEqual(resumen_del_dia()["por_origen"], {"facebook": 1, "whatsapp": 1, "tiktok": 1})
