from datetime import date, datetime, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from avisos.models import Aviso
from comunidad.models import Post
from cuentas.models import Usuario
from directorio.busqueda import buscan_personal
from directorio.models import Perfil, Zona


class FiltrosYOrdenDirectorioTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.get(slug="gamarra")
        self.url = reverse("directorio:explorar", args=["talleres"])

    def test_filtros_frecuentes_y_orden_son_visibles(self):
        # Crear datos para que frecuentes() tenga opciones (Perfil SIN dueño con aviso personal)
        from datetime import timedelta
        from django.utils import timezone
        from avisos.models import Aviso
        from cuentas.models import Usuario
        from django.core.cache import cache

        # Limpiar cache de búsqueda para evitar interferencia de tests previos
        cache.clear()

        u = Usuario.objects.create_user("987654321", "Taller Sin Dueño")
        perfil = Perfil.objects.create(
            tipo="taller", nombre="Taller Sin Dueño", zona=self.zona, dueno=u,  # 07-12-2026: solo registrados
            creado=timezone.now(), tiene_dueno=True,
            ultimo_anuncio=timezone.now().date()
        )
        Aviso.objects.create(perfil=perfil, autor=u, tipo="personal", estado="activo",
                            titulo="Se necesita costurera", zona=self.zona,
                            creado=timezone.now(), vence=timezone.now() + timedelta(days=10))

        r = self.client.get(self.url)
        self.assertContains(r, 'aria-label="Filtros rápidos"')
        self.assertContains(r, 'aria-label="Ordenar resultados"')
        self.assertContains(r, "Buscan personal ahora")
        self.assertContains(r, "Zona: Gamarra")
        self.assertContains(r, "?zona=gamarra")
        # Claude 27-11-2026 (laterales + council): «Ordenar» es un selector que se aplica al elegir
        self.assertContains(r, '<option value="nuevos">')
        self.assertContains(r, 'name="orden" value="mejor"')
        self.assertContains(r, 'aria-labelledby="t-filtros-lat"')  # barra lateral de filtros en escritorio

    def test_quitar_un_pill_no_borra_los_otros_valores(self):
        r = self.client.get(self.url, {"zona": ["gamarra", "ate"]})
        html = r.content.decode()
        # council a11y: un filtro activo no es «la página actual» → aria-current="true"
        self.assertIn('href="?zona=ate" aria-current="true" aria-label="Quitar filtro Zona: Gamarra"', html)
        self.assertIn('href="?zona=gamarra" aria-current="true" aria-label="Quitar filtro Zona: Ate"', html)

    def test_elegir_nuevos_cambia_el_orden(self):
        # Perfiles con tiene_dueno=True para que ordenen por puntaje_orden (el orden "mejor" usa -tiene_dueno, -puntaje_orden)
        # Percy 07-12-2026: el Directorio solo muestra fichas con dueño (registradas)
        viejo = Perfil.objects.create(tipo="taller", nombre="Viejo", zona=self.zona, dueno=Usuario.objects.create_user("981110001", "Viejo"),
                                      creado=timezone.now() - timedelta(days=40), tiene_dueno=True, puntaje_orden=5)
        nuevo = Perfil.objects.create(tipo="taller", nombre="Nuevo", zona=self.zona, dueno=Usuario.objects.create_user("981110002", "Nuevo"),
                                      creado=timezone.now(), tiene_dueno=True, puntaje_orden=1)
        # Con orden "mejor" (default), viejo debe ir primero por mayor puntaje_orden
        self.assertEqual(self.client.get(self.url).context["pagina"].object_list[0].pk, viejo.pk)
        # Con orden "nuevos", nuevo debe ir primero por fecha de creación más reciente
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
        self.assertContains(r, "ficha actualizada")  # council UI 07-12-2026: texto más corto y en gris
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
        self.assertContains(r, "Ficha creada", count=2)
        # Percy 25-11-2026: la tarjeta ya no muestra «Datos actualizados» (era la fecha de nuestra sincronización)
        self.assertNotContains(r, "Datos actualizados")
        # Percy 28-12-2026: salen siempre las dos fechas (la del anuncio, aunque no se sepa la hora)
        self.assertContains(r, '<time datetime="2026-11-20"')

    def test_tarjeta_muestra_fecha_y_hora_del_ultimo_anuncio(self):
        u = Usuario.objects.create_user("984444445", "Con hora")
        zona = Zona.objects.get(slug="gamarra")
        Perfil.objects.create(tipo="taller", nombre="Con hora", dueno=u, zona=zona,
                              ultimo_anuncio=date(2026, 11, 25),
                              enlaces=[{"fecha": "2026-11-25 09:42", "url": "https://ejemplo.test/anuncio"}])

        r = self.client.get(reverse("directorio:explorar", args=["talleres"]))
        self.assertContains(r, '<time datetime="2026-11-25T09:42"')
        self.assertContains(r, "25 nov, 9:42 a. m.")

    def test_tarjeta_muestra_busca_personal_con_hora_y_badge(self):
        u = Usuario.objects.create_user("984444446", "Busca personal")
        zona = Zona.objects.get(slug="gamarra")
        perfil = Perfil.objects.create(tipo="taller", nombre="Busca personal", dueno=u, zona=zona,
                                       ultimo_anuncio=date(2026, 11, 22))
        Aviso.objects.create(perfil=perfil, autor=None, tipo=Aviso.Tipo.PERSONAL,
                             origen=Aviso.Origen.IMPORTADO, titulo="Necesito costureros",
                             detalle="Necesito costureros para polos", zona=zona,
                             creado=timezone.make_aware(datetime(2026, 11, 22, 13, 17)),
                             vence=timezone.now() + timedelta(days=10),
                             estado=Aviso.Estado.ACTIVO)
        momento = perfil.ultimo_anuncio_momento
        self.assertEqual(momento["etiqueta"], "Busca personal")
        self.assertEqual(momento["iso"], "2026-11-22T13:17")
        self.assertTrue(buscan_personal(Perfil.objects.all()).filter(pk=perfil.pk).exists())
        r = self.client.get(reverse("directorio:explorar", args=["talleres"]))
        self.assertContains(r, '<time datetime="2026-11-22T13:17"')
        self.assertContains(r, "Busca personal:")
        self.assertContains(r, "22 nov, 1:17 p. m.")
        self.assertContains(r, "Busca: personal")
        self.assertContains(r, "Ficha creada:", count=1)  # Percy 28-12-2026: la fecha de la ficha sale siempre

    def test_aviso_que_no_es_de_personal_tambien_muestra_su_fecha(self):
        u = Usuario.objects.create_user("984444447", "Con aviso")
        zona = Zona.objects.get(slug="gamarra")
        perfil = Perfil.objects.create(tipo="taller", nombre="Con aviso", dueno=u, zona=zona)
        Aviso.objects.create(perfil=perfil, autor=u, tipo=Aviso.Tipo.TALLER, titulo="Busco taller de bordado",
                             detalle="Bordado de polos", zona=zona, vence=timezone.now() + timedelta(days=10),
                             creado=timezone.make_aware(datetime(2026, 11, 22, 13, 17)), estado=Aviso.Estado.ACTIVO)
        r = self.client.get(reverse("directorio:explorar", args=["talleres"]))
        self.assertContains(r, 'Aviso: <time datetime="2026-11-22T13:17"')
        self.assertContains(r, "Ficha creada:", count=1)

    def test_ordenar_por_fecha_de_creacion_de_la_ficha(self):
        zona = Zona.objects.get(slug="gamarra")
        # la más antigua gana en todo lo demás (reseñas, descripción, anuncio nuevo) y aun así va al final
        for i, (nombre, dias, extra) in enumerate([
                ("Vieja", 30, {"descripcion": "Taller", "puntaje_orden": 5, "ultimo_anuncio": date(2026, 12, 20)}),
                ("Nueva", 1, {}), ("Media", 10, {"descripcion": "Taller"})]):
            u = Usuario.objects.create_user(f"98555555{i}", nombre)
            Perfil.objects.create(tipo="taller", nombre=nombre, dueno=u, zona=zona, tiene_dueno=True,
                                  creado=timezone.now() - timedelta(days=dias), **extra)
        r = self.client.get(reverse("directorio:explorar", args=["talleres"]), {"orden": "creacion"})
        self.assertEqual([p.nombre for p in r.context["pagina"].object_list], ["Nueva", "Media", "Vieja"])
        self.assertContains(r, '<option value="creacion" selected>Ficha más nueva')
