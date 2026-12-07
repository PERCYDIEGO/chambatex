"""Percy 25-11-2026: cada tipo de ficha tiene su ícono y color, el mismo en pestañas, tarjetas y ficha."""
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario
from directorio.models import Perfil, Zona
from sitio.templatetags.chambatex import clase_tipo, icono_tipo, nombre_tipo


class IconosPorTipoTests(TestCase):
    def test_filtros_aceptan_ficha_tipo_o_ruta(self):
        self.assertEqual(icono_tipo("taller"), "ph-factory")
        self.assertEqual(icono_tipo("maquinistas"), "ph-needle")
        self.assertEqual(icono_tipo("proveedores"), "ph-scissors")
        self.assertEqual(nombre_tipo("proveedor"), "Servicio")
        self.assertEqual(clase_tipo(Perfil(tipo="tienda")), "tipo-tienda")
        # los cuatro íconos son distintos
        self.assertEqual(len({icono_tipo(t) for t in ("taller", "maquinista", "proveedor", "tienda")}), 4)

    def test_tarjeta_y_ficha_muestran_la_insignia_del_tipo(self):
        u = Usuario.objects.create_user("984444445", "Juan")
        p = Perfil.objects.create(tipo="maquinista", nombre="Juan remallador", dueno=u, zona=Zona.objects.get(slug="gamarra"))
        lista = self.client.get(reverse("directorio:explorar", args=["maquinistas"]))
        self.assertContains(lista, 'class="chip-tipo tipo-maquinista"')
        self.assertContains(lista, "ph-needle")
        ficha = self.client.get(p.get_absolute_url())
        self.assertContains(ficha, 'class="chip-tipo tipo-maquinista"')
        self.assertContains(ficha, "Personal</span>")


class SoloRecientesTests(TestCase):
    """Percy 25-11-2026: en las listas solo fichas importadas con anuncio de los últimos 7 días; nada se borra."""
    def test_importada_vieja_sale_de_listas_pero_su_enlace_sigue(self):
        from datetime import timedelta
        from django.utils import timezone
        zona = Zona.objects.get(slug="gamarra")
        hoy = timezone.localdate()
        nueva = Perfil.objects.create(tipo="taller", nombre="Taller nuevo", origen="importado", zona=zona, ultimo_anuncio=hoy)
        vieja = Perfil.objects.create(tipo="taller", nombre="Taller viejo", origen="importado", zona=zona,
                                      ultimo_anuncio=hoy - timedelta(days=8))
        con_dueno = Perfil.objects.create(tipo="taller", nombre="Taller con dueño", zona=zona,
                                          dueno=Usuario.objects.create_user("984444446", "Rosa"))
        # Percy 07-12-2026: «en el directorio solo los que se han registrado en ChambaTex»: ni la importada nueva
        # ni la vieja salen en la lista ni en el sitemap; su enlace sigue abriendo (reclamo y avisos lo usan)
        lista = self.client.get(reverse("directorio:explorar", args=["talleres"]))
        self.assertContains(lista, con_dueno.get_absolute_url())
        self.assertNotContains(lista, nueva.get_absolute_url())
        self.assertNotContains(lista, vieja.get_absolute_url())
        for p in (nueva, vieja):
            self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 200)  # no se borra
        sitemap = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn(vieja.get_absolute_url(), sitemap)
        self.assertNotIn(nueva.get_absolute_url(), sitemap)


class QueHacesYAvatarTests(TestCase):
    """Percy 25-11-2026: al registrarse elige qué hace; negocio = local dibujado, persona = personaje."""
    def test_negocio_lleva_local_y_persona_personaje(self):
        from sitio.templatetags.chambatex import personaje
        local = str(personaje(Perfil(tipo="taller", nombre="Confecciones Rosa", slug="rosa", origen="registro")))
        self.assertIn(">CR</text>", local)
        persona = str(personaje(Perfil(tipo="maquinista", nombre="Juan", slug="juan")))
        self.assertNotIn("<text", persona)

    def test_vista_previa_de_negocio_sanea_iniciales(self):
        r = self.client.get("/avatar/previa/", {"tipo": "tienda", "ini": "<b>x9", "ropa": "2"})
        self.assertEqual(r.status_code, 200)
        self.assertIn(">BX</text>", r.content.decode())
        self.assertNotIn("<b>", r.content.decode())

    def test_taller_que_busca_personal_va_a_publicar_su_aviso(self):
        u = Usuario.objects.create_user("984444447", "Usuario 1")
        self.client.force_login(u)
        r = self.client.post(reverse("cuentas:bienvenida"), {"nombre": "Taller Lucho", "rol": "taller_personal"})
        self.assertEqual(r.status_code, 302)
        # alta en 3 pasos (27-11-2026): el paso 3 es escribir su aviso «Busco personal»
        self.assertEqual(r["Location"], "/cuenta/empecemos/?que=personal")
        u.refresh_from_db()
        self.assertEqual(u.rol, "taller")
        self.assertEqual(Perfil.objects.get(dueno=u).tipo, "taller")

    def test_personal_crea_ficha_de_persona(self):
        u = Usuario.objects.create_user("984444448", "Usuario 2")
        self.client.force_login(u)
        self.client.post(reverse("cuentas:bienvenida"), {"nombre": "Marta muestrista", "rol": "personal"})
        u.refresh_from_db()
        self.assertEqual((u.rol, Perfil.objects.get(dueno=u).tipo), ("maquinista", "maquinista"))
