"""Percy 29-11-2026: la portada también lleva a máquinas, técnicos, cursos de costura e insumos (hilos, telas, avíos)."""
from django.core.cache import cache
from django.test import TestCase

from directorio.models import Perfil, Servicio, Zona


class MasParaTuTallerTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_existe_servicio_cursos_de_costura(self):
        s = Servicio.objects.get(slug="cursos-de-costura")
        self.assertTrue(s.activo)
        self.assertEqual(s.icono, "ph-book-open")  # está en el recorte de íconos Phosphor del sitio

    def test_portada_muestra_los_cuatro_accesos(self):
        r = self.client.get("/")
        for texto in ["También en ChambaTex", "Busco máquina", "Técnico de máquinas", "Cursos de costura", "Hilos e insumos",
                      "?servicio=tecnico-de-maquinas", "?servicio=cursos-de-costura", "Aprende o publica tu curso"]:
            self.assertContains(r, texto)
        # Percy 01-12-2026: «Máquinas» no se repite: ya es el atajo «Busco máquina»
        self.assertNotContains(r, "<b>Máquinas<span")

    def test_con_menos_de_3_invita_a_publicar(self):
        zona = Zona.objects.first()
        p = Perfil.objects.create(tipo="proveedor", nombre="Academia Lima", zona=zona)
        p.servicios.set(Servicio.objects.filter(slug="cursos-de-costura"))
        # con menos de 3 no se muestra el número (council UX): se invita a publicar
        self.assertContains(self.client.get("/"), "Aprende o publica tu curso")

    def test_buscador_tecnico_curso_e_hilos(self):
        casos = {
            "técnico de remalladora": "/proveedores/?servicio=tecnico-de-maquinas",
            "reparación de máquina recta": "/proveedores/?servicio=tecnico-de-maquinas",
            "curso de costura": "/proveedores/?servicio=cursos-de-costura",
            "clases de corte": "/proveedores/?servicio=cursos-de-costura",
        }
        for q, destino in casos.items():
            self.assertEqual(self.client.get("/buscar/", {"q": q})["Location"], destino, q)
        ojal = Perfil.objects.create(tipo="proveedor", nombre="Ojal y botón Gamarra", zona=Zona.objects.first())
        ojal.servicios.set(Servicio.objects.filter(slug="ojal-y-boton"))
        # council QA: búsquedas de chamba, servicios y prendas no se desvían
        for q, parte in {"aprendiz de costura": "/maquinistas/", "se necesita mecánico": "", "ojales y botones": "/proveedores/",
                         "toda clase de polos": "/talleres/"}.items():
            loc = self.client.get("/buscar/", {"q": q})["Location"]
            self.assertNotIn("cursos-de-costura", loc, q)
            self.assertNotIn("tecnico-de-maquinas", loc, q)
            self.assertNotIn("/tiendas/", loc, q)
        # «hilos» va a tiendas cuando hay una que los vende
        from directorio.models import Rubro
        t = Perfil.objects.create(tipo="tienda", nombre="Hilos del Norte", zona=Zona.objects.first())
        t.rubros.set(Rubro.objects.filter(slug="hilos"))
        self.assertEqual(self.client.get("/buscar/", {"q": "hilos"})["Location"], "/tiendas/?q=hilos")
        # «remalladora 4 hilos» sigue siendo una máquina y «ficha técnica» no es un técnico
        self.assertIn("/maquinas/", self.client.get("/buscar/", {"q": "remalladora 4 hilos"})["Location"])
        self.assertNotIn("tecnico-de-maquinas", self.client.get("/buscar/", {"q": "ficha técnica"})["Location"])

    def test_cursos_sin_fichas_invita_a_publicar(self):
        r = self.client.get("/proveedores/", {"servicio": "cursos-de-costura"})
        self.assertContains(r, "Quiero aprender")
        self.assertContains(r, "Enseño costura")
        r = self.client.get("/proveedores/", {"servicio": "tecnico-de-maquinas"})
        self.assertContains(r, "Se malogró mi máquina")
        # con un filtro de zona ya no dice «aún no hay»: ofrece quitar filtros (council QA)
        zona = Zona.objects.first()
        r = self.client.get("/proveedores/", {"servicio": "cursos-de-costura", "zona": zona.slug})
        self.assertNotContains(r, "Quiero aprender")


class CorrigeTodoTests(TestCase):
    """Percy 29-11-2026 «corrige todo»: insumos, servicios nombrados y filtros sin repetir."""

    def setUp(self):
        cache.clear()

    def test_telas_va_a_tiendas_aunque_no_haya(self):
        r = self.client.get("/buscar/", {"q": "telas"})
        self.assertEqual(r["Location"], "/tiendas/?q=telas")
        r = self.client.get("/tiendas/", {"q": "telas"})
        self.assertContains(r, "Aún no hay tiendas con «telas»")
        self.assertContains(r, "?tipo=compra&amp;categoria=insumo")

    def test_ojales_y_botones_va_al_servicio(self):
        self.assertEqual(self.client.get("/buscar/", {"q": "ojales y botones"})["Location"],
                         "/proveedores/?servicio=ojal-y-boton")

    def test_filtro_activo_no_se_repite(self):
        r = self.client.get("/proveedores/", {"servicio": "cursos-de-costura"})
        self.assertEqual(r.content.decode().count(">Servicio: Cursos de costura"), 1)  # visible una vez (el aria-label es de la misma pastilla)
