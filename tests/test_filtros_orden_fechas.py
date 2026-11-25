from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from avisos.models import Aviso
from comunidad.models import Post
from cuentas.models import Usuario
from directorio.models import Perfil, Zona


class FiltrosYOrdenDirectorioTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.get(slug="gamarra")
        self.url = reverse("directorio:explorar", args=["talleres"])

    def test_filtros_frecuentes_y_orden_son_visibles(self):
        r = self.client.get(self.url)
        self.assertContains(r, 'aria-label="Filtros rápidos"')
        self.assertContains(r, 'aria-label="Ordenar resultados"')
        self.assertContains(r, "Buscan personal ahora")
        self.assertContains(r, "Zona: Gamarra")
        self.assertContains(r, "?zona=gamarra")
        self.assertContains(r, "?orden=nuevos")
        self.assertContains(r, 'name="orden" value="mejor"')

    def test_quitar_un_pill_no_borra_los_otros_valores(self):
        r = self.client.get(self.url, {"zona": ["gamarra", "ate"]})
        html = r.content.decode()
        self.assertIn('href="?zona=ate" aria-current="page" aria-label="Quitar filtro Zona: Gamarra"', html)
        self.assertIn('href="?zona=gamarra" aria-current="page" aria-label="Quitar filtro Zona: Ate"', html)

    def test_elegir_nuevos_cambia_el_orden(self):
        viejo = Perfil.objects.create(tipo="taller", nombre="Viejo", zona=self.zona,
                                      creado=timezone.now() - timedelta(days=40), puntaje_orden=5)
        nuevo = Perfil.objects.create(tipo="taller", nombre="Nuevo", zona=self.zona,
                                      creado=timezone.now(), puntaje_orden=1)
        self.assertEqual(self.client.get(self.url).context["pagina"].object_list[0].pk, viejo.pk)
        r = self.client.get(self.url, {"orden": "nuevos"})
        self.assertEqual(r.context["pagina"].object_list[0].pk, nuevo.pk)


class FiltrosYOrdenAvisosTests(TestCase):
    def setUp(self):
        self.url = reverse("avisos:lista")
        self.zona = Zona.objects.get(slug="gamarra")

    def _aviso(self, celular, nombre, puntaje, titulo):
        u = Usuario.objects.create_user(celular, nombre)
        perfil = Perfil.objects.create(tipo="taller", nombre=nombre, dueno=u, zona=self.zona, puntaje_orden=puntaje)
        return Aviso.objects.create(autor=u, perfil=perfil, tipo="personal", titulo=titulo,
                                    detalle="Se necesita costurera", zona=self.zona,
                                    vence=timezone.now() + timedelta(days=10))

    def test_orden_y_fechas_visibles(self):
        mejor = self._aviso("981111111", "Taller mejor", 5, "Aviso mejor calificado")
        self._aviso("982222222", "Taller otro", 1, "Aviso otro")
        r = self.client.get(self.url, {"orden": "calificacion"})
        self.assertContains(r, 'aria-label="Ordenar avisos"')
        self.assertContains(r, "Mejor calificados")
        self.assertContains(r, "Publicado el")
        self.assertContains(r, "Datos de la ficha actualizados")
        self.assertContains(r, '<time datetime="')
        self.assertEqual(r.context["pagina"].object_list[0].pk, mejor.pk)


class FiltrosYOrdenComunidadTests(TestCase):
    def test_orden_utiles_y_fecha_visibles(self):
        u = Usuario.objects.create_user("983333333", "Ana")
        Post.objects.create(autor=u, tipo="pregunta", titulo="Poco util", votos=1)
        util = Post.objects.create(autor=u, tipo="pregunta", titulo="Muy util", votos=9)
        r = self.client.get(reverse("comunidad:lista"), {"orden": "utiles"})
        self.assertContains(r, 'aria-label="Ordenar preguntas"')
        self.assertContains(r, "Más útiles")
        self.assertContains(r, "Publicado el")
        self.assertEqual(r.context["pagina"].object_list[0].pk, util.pk)


class FechasEnTarjetasTests(TestCase):
    def test_tarjeta_con_anuncio_y_ficha_sin_anuncio(self):
        u = Usuario.objects.create_user("984444444", "Ana")
        zona = Zona.objects.get(slug="gamarra")
        Perfil.objects.create(tipo="taller", nombre="Con anuncio", dueno=u, zona=zona,
                              ultimo_anuncio=date(2026, 11, 20))
        Perfil.objects.create(tipo="taller", nombre="Sin anuncio", dueno=u, zona=zona)
        r = self.client.get(reverse("directorio:explorar", args=["talleres"]))
        self.assertContains(r, "Último anuncio:")
        self.assertContains(r, "En ChambaTex desde")
        # Percy 25-11-2026: la tarjeta ya no muestra «Datos actualizados» (era la fecha de nuestra sincronización)
        self.assertNotContains(r, "Datos actualizados")
        self.assertContains(r, '<time datetime="2026-11-20"')
