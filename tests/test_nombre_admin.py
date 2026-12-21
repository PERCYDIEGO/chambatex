from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario
from sitio.templatetags.chambatex import es_admin


class NombreYAdminTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = Usuario.objects.create_user(celular="955000111", password="clave-segura-1", nombre="Ana Pérez", rol="taller")

    def test_guardar_nombre_cierra_la_seccion(self):
        self.client.force_login(self.u)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "Ana Lucía Pérez"})
        self.assertRedirects(r, reverse("inicio"), fetch_redirect_response=False)
        self.u.refresh_from_db()
        self.assertEqual(self.u.nombre, "Ana Lucía Pérez")

    def test_nombre_invalido_se_queda_en_el_formulario(self):
        self.client.force_login(self.u)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "A"})
        self.assertEqual(r.status_code, 200)

    def test_es_admin_solo_superusuarios(self):
        adm = Usuario.objects.create_superuser(celular="955000222", password="clave-segura-2")
        self.assertTrue(es_admin(adm))
        cache.clear()
        self.assertFalse(es_admin(self.u))


class DestacadoAdminTests(TestCase):
    def test_ficha_y_aviso_del_admin_salen_siempre_destacados(self):
        from avisos.models import Aviso
        from directorio.models import Perfil
        from sitio.destacado_admin import SIEMPRE

        adm = Usuario.objects.create_superuser(celular="955000333", password="clave-segura-3")
        otro = Usuario.objects.create_user(celular="955000444", password="clave-segura-4", nombre="Otro", rol="taller")
        pa = Perfil.objects.create(tipo="taller", nombre="Taller admin", dueno=adm, descripcion="x")
        po = Perfil.objects.create(tipo="taller", nombre="Taller otro", dueno=otro, descripcion="x")
        pa.refresh_from_db()
        po.refresh_from_db()
        self.assertEqual(pa.destacado_hasta, SIEMPRE)
        self.assertTrue(pa.destacado)
        self.assertIsNone(po.destacado_hasta)
        av = Aviso.objects.create(autor=adm, tipo=Aviso.Tipo.PERSONAL, titulo="Busco costurera", detalle="x")
        av.refresh_from_db()
        self.assertEqual(av.destacado_hasta, SIEMPRE)


class RegresionesCouncilTests(TestCase):
    def test_nombre_vuelve_a_donde_estabas_pero_no_a_sitios_externos(self):
        u = Usuario.objects.create_user(celular="955000555", password="clave-segura-5", nombre="Luis Ríos", rol="taller")
        self.client.force_login(u)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "Luis Ríos R", "next": "/avisos/?mios=1"})
        self.assertRedirects(r, "/avisos/?mios=1", fetch_redirect_response=False)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "Luis Ríos S", "next": "https://malo.example/x"})
        self.assertRedirects(r, "/", fetch_redirect_response=False)

    def test_ficha_sin_dueno_no_es_admin_aunque_su_id_coincida(self):
        from directorio.models import Perfil

        adm = Usuario.objects.create_superuser(celular="955000666", password="clave-segura-6")
        huerfana = Perfil.objects.create(tipo="taller", nombre="Importada", descripcion="x")
        Perfil.objects.filter(pk=huerfana.pk).update(id=adm.pk + 100000)
        huerfana = Perfil.objects.get(nombre="Importada")
        self.assertIsNone(huerfana.dueno_id)
        self.assertFalse(es_admin(huerfana))
        self.assertFalse(es_admin(None))


class NombresUnicosTests(TestCase):
    def test_nombre_repetido_se_rechaza_sin_importar_mayusculas(self):
        Usuario.objects.create_user(celular="955000701", password="clave-segura-7", nombre="Taller Los Andes", rol="taller")
        otro = Usuario.objects.create_user(celular="955000702", password="clave-segura-8", nombre="Usuario 702", rol="taller")
        self.client.force_login(otro)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "  taller   los andes "})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ya lo usa otra cuenta")
        otro.refresh_from_db()
        self.assertEqual(otro.nombre, "Usuario 702")

    def test_puedes_guardar_tu_propio_nombre_otra_vez(self):
        u = Usuario.objects.create_user(celular="955000703", password="clave-segura-9", nombre="Rosa Quispe", rol="taller")
        self.client.force_login(u)
        r = self.client.post(reverse("cuentas:nombre"), {"nombre": "Rosa Quispe"})
        self.assertEqual(r.status_code, 302)

    def test_nombre_provisional_no_se_repite(self):
        # dos celulares que terminan igual: el segundo «Usuario» usa más dígitos
        Usuario.objects.create_user(celular="955000123", password="clave-segura-0", nombre="Usuario 123", rol="taller")
        from cuentas.forms import nombre_en_uso
        self.assertTrue(nombre_en_uso("usuario 123"))
        self.assertFalse(nombre_en_uso("Usuario 5123"))
