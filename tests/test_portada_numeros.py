"""Percy 13-12-2026: cada número de «talleres buscan personal» en la portada es lo que se ve al tocar su enlace."""
import html
import re
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso
from directorio.models import Especialidad, Perfil, Zona


class PortadaNumerosTest(TestCase):
    def setUp(self):
        cache.clear()
        ofs = [Especialidad.objects.get_or_create(slug=s, defaults={"nombre": n})[0]
               for s, n in (("remalladora", "Remalladora"), ("rectista", "Rectista"))]
        zonas = [Zona.objects.get_or_create(slug=s, defaults={"nombre": n})[0] for s, n in (("ate", "Ate"), ("comas", "Comas"))]
        ahora = timezone.now()
        for i, dias in enumerate((0, 2, 5, 9, 12, 20)):  # el de 20 días sigue vigente: también cuenta
            p = Perfil.objects.create(nombre=f"Taller {i}", slug=f"taller-num-{i}", tipo="taller", zona=zonas[i % 2], origen="importado",
                                      ultimo_anuncio=timezone.localdate() - timedelta(days=dias))
            p.busca_personal.add(ofs[i % 2])
            a = Aviso.objects.create(perfil=p, tipo="personal", titulo="Se necesita personal", zona=zonas[i % 2], detalle="Gamarra, late",
                                     vence=ahora + timedelta(days=10))
            Aviso.objects.filter(pk=a.pk).update(creado=ahora - timedelta(days=dias))

    def test_cada_numero_es_lo_que_se_ve_al_tocarlo(self):
        h = self.client.get("/").content.decode()
        tablero = h[h.index('class="den-tablero"'):]
        self.assertIn("<b>6</b><span>avisos de talleres que buscan personal", tablero)
        enlaces = re.findall(r'<li><a href="([^"]+)">.*?<b>([\d,.]+)</b>', tablero, re.S)
        self.assertEqual(len(enlaces), 4)
        for url, n in enlaces:
            url = html.unescape(url)
            self.assertEqual(self.client.get(url + "&conteo=1").json()["n"], int(n), url)
        self.assertNotIn("fecha=", tablero)
        # el enlace viejo con 14 días también da el total
        self.assertEqual(self.client.get("/avisos/?tipo=personal&fecha=14d&conteo=1").json()["n"], 6)


class UsuariosActivosSoloAdminTest(TestCase):
    """Percy 14-12-2026: «solo pa el admin» el número de usuarios activos en la portada, con coma de miles."""

    def setUp(self):
        cache.clear()
        from django.contrib.auth import get_user_model
        U = get_user_model()
        self.admin = U.objects.create_user(celular="900000001", password="x", nombre="Admin", is_staff=True)
        for i in range(1, 4):
            U.objects.create_user(celular=f"91000000{i}", password="x", nombre=f"U{i}")

    def test_anonimo_no_lo_ve(self):
        self.assertNotIn("usuarios activos", self.client.get("/").content.decode())

    def test_admin_lo_ve(self):
        self.client.force_login(self.admin)
        h = self.client.get("/").content.decode()
        self.assertRegex(h, r"<b>3</b> cuentas registradas")
        self.assertRegex(h, r"<b>\d+</b> en línea ahora")


class UbicacionObligatoriaTest(TestCase):
    """Percy 14-12-2026: dirección exacta y GPS obligatorios; las máquinas solo se destacan con foto."""

    def test_checklist_pide_direccion_y_gps(self):
        from django.contrib.auth import get_user_model
        u = get_user_model().objects.create_user(celular="920000001", password="x", nombre="Maq", rol="maquinista")
        p = Perfil.objects.create(nombre="Maq", slug="maq-gps", tipo="maquinista", dueno=u, origen="registro")
        claves = {d["clave"]: d["listo"] for d in p.datos_ficha()}
        self.assertFalse(claves["direccion"])
        self.assertFalse(claves["gps"])
        p.direccion, p.latitud, p.longitud = "Av. Los Álamos 320, Comas", "-11.950000", "-77.050000"
        p.save()
        claves = {d["clave"]: d["listo"] for d in Perfil.objects.get(pk=p.pk).datos_ficha()}
        self.assertTrue(claves["direccion"] and claves["gps"])

    def test_gps_no_bloquea_pero_direccion_si(self):
        from directorio.forms import PerfilForm
        f = PerfilForm({"nombre": "Taller X", "direccion": "Jr. Gamarra 1050, galería El Rey"}, tipo="taller")
        f.is_valid()
        self.assertNotIn("latitud", f.errors)
        f2 = PerfilForm({"nombre": "Taller X", "direccion": "corta"}, tipo="taller")
        self.assertIn("direccion", f2.errors)

    def test_aviso_y_formulario_con_gps(self):
        from django.contrib.auth import get_user_model
        u = get_user_model().objects.create_user(celular="920000002", password="x", nombre="Taller Y", rol="taller")
        Perfil.objects.create(nombre="Taller Y", slug="taller-y-gps", tipo="taller", dueno=u, origen="registro")
        self.client.force_login(u)
        h = self.client.get("/").content.decode()
        self.assertIn("aviso-ubicacion", h)
        self.assertIn("#id_direccion", h)
        f = self.client.get("/mi-ficha/").content.decode()
        self.assertIn("data-gps-boton", f)
        self.assertNotIn("aviso-ubicacion", f)

    def test_maquina_destacada_solo_con_foto(self):
        from datetime import timedelta
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile
        from directorio.maquinas import items_talleres
        from directorio.models import MaquinaPerfil, TipoMaquina
        u = get_user_model().objects.create_user(celular="920000003", password="x", nombre="Taller Z", rol="taller")
        p = Perfil.objects.create(nombre="Taller Z", slug="taller-z-dest", tipo="taller", dueno=u, origen="registro",
                                  destacado_hasta=timezone.now() + timedelta(days=5), ultimo_anuncio=timezone.localdate())
        t1, t2 = TipoMaquina.objects.all()[:2]
        from tests.test_confianza import foto as _foto
        foto = _foto("m.jpg")
        MaquinaPerfil.objects.create(perfil=p, tipo=t1, estado="usada")
        MaquinaPerfil.objects.create(perfil=p, tipo=t2, estado="usada", foto=foto)
        por_tipo = {i.tipos[0]: i.destacado for i in items_talleres() if i.perfil.pk == p.pk}
        self.assertEqual(por_tipo.get(t1.slug), False)
        self.assertEqual(por_tipo.get(t2.slug), True)
