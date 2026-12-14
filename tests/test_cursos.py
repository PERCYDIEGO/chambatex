"""Percy 14-12-2026: /cursos/ con 3 cursos, temario y «Avísame cuando abra»."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from cuentas.models import Usuario
from sitio.models import Curso, InteresCurso


class CursosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.curso = Curso.objects.get(slug="aprende-a-coser")
        self.url = self.curso.get_absolute_url()

    def test_lista_y_temarios(self):
        r = self.client.get("/cursos/")
        for slug, modulos, clases in [("aprende-a-coser", 4, 14), ("tu-taller", 5, 18), ("crea-tu-marca", 6, 21)]:
            c = Curso.objects.get(slug=slug)
            self.assertEqual((len(c.modulos), c.n_clases), (modulos, clases), slug)
            self.assertContains(r, c.get_absolute_url())
            d = self.client.get(c.get_absolute_url())
            for m in c.modulos:
                self.assertContains(d, m["titulo"])

    def test_oculto_da_404(self):
        Curso.objects.filter(pk=self.curso.pk).update(activo=False)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertNotContains(self.client.get("/cursos/"), self.url)

    def test_visitante_deja_su_celular_una_sola_vez(self):
        for cel in ("+51 987 654 321", "987654321"):
            r = self.client.post(self.url, {"celular": cel}, follow=True)
            self.assertContains(r, "Listo, te avisaremos")
            self.assertNotContains(r, "987654321")  # el celular nunca va en el HTML
        self.assertEqual(InteresCurso.objects.get().celular, "987654321")
        self.assertContains(self.client_class().get(self.url), "Avísame cuando abra")  # otro navegador no ve que está anotado

    def test_celular_malo_muestra_error(self):
        for cel in ("", "12345"):
            r = self.client.post(self.url, {"celular": cel})
            self.assertContains(r, 'aria-invalid="true"')
        self.assertEqual(InteresCurso.objects.count(), 0)

    def test_corregir_numero_borra_solo_lo_que_creo_este_navegador(self):
        self.client.post(self.url, {"celular": "987654321"})
        self.assertContains(self.client.get(self.url), "<b>321</b>")
        otro = self.client_class()
        otro.post(self.url, {"celular": "987654321"})  # ya estaba: no es suyo
        otro.post(self.url, {"accion": "quitar"})
        self.assertEqual(InteresCurso.objects.count(), 1)
        self.assertContains(self.client.post(self.url, {"accion": "quitar"}, follow=True), "Avísame cuando abra")
        self.assertEqual(InteresCurso.objects.count(), 0)

    def test_anotar_a_otra_persona_conserva_el_primero(self):
        self.client.post(self.url, {"celular": "987654321"})
        self.client.post(self.url, {"accion": "otro"})
        self.client.post(self.url, {"celular": "987654322"})
        self.assertEqual(InteresCurso.objects.count(), 2)

    def _cuenta(self, verificado):
        u = Usuario.objects.create_user("987111222", "Rosa", "clave-larga-123", celular_verificado=verificado)
        self.client.force_login(u)
        return u

    def test_con_cuenta_es_un_toque(self):
        u = self._cuenta(False)
        self.assertContains(self.client.post(self.url, {"celular": "999999999"}, follow=True), "Listo, te avisaremos")
        self.assertEqual(InteresCurso.objects.get().usuario, u)
        self.client.post(self.url, {"accion": "quitar"})
        self.assertEqual(InteresCurso.objects.count(), 0)

    def test_sin_verificar_no_ve_ni_borra_el_pedido_de_otro(self):
        InteresCurso.objects.create(curso=self.curso, celular="987111222")
        self._cuenta(False)
        self.assertContains(self.client.get(self.url), "Avísame cuando abra")
        self.client.post(self.url)
        self.client.post(self.url, {"accion": "quitar"})
        self.client.post("/cuenta/eliminar/", {"confirmar": "ELIMINAR"})
        self.assertEqual(InteresCurso.objects.count(), 1)

    def test_verificado_lo_ve_y_se_borra_con_la_cuenta(self):
        InteresCurso.objects.create(curso=self.curso, celular="987111222")
        self._cuenta(True)
        self.assertContains(self.client.get(self.url), "Listo, te avisaremos")
        self.client.post("/cuenta/eliminar/", {"confirmar": "ELIMINAR"})
        self.assertEqual(InteresCurso.objects.count(), 0)

    def test_limite_por_conexion_no_cuenta_errores(self):
        for _ in range(5):
            self.client_class().post(self.url, {"celular": "1"})
        for n in range(61):
            r = self.client_class().post(self.url, {"celular": f"9876543{n:02d}"})
        self.assertContains(r, "muchos pedidos")
        self.assertEqual(InteresCurso.objects.count(), 60)

    def test_se_borra_a_los_plazos_de_la_politica(self):
        ahora = timezone.now()
        for n, dias, avisado in [(1, 366, None), (2, 100, 31), (3, 300, None), (4, 100, 5)]:
            InteresCurso.objects.create(curso=self.curso, celular=f"98700000{n}", creado=ahora - timedelta(days=dias),
                                        avisado=ahora - timedelta(days=avisado) if avisado else None)
        InteresCurso.limpiar()
        self.assertEqual(sorted(InteresCurso.objects.values_list("celular", flat=True)), ["987000003", "987000004"])

    def test_sin_profesores_no_promete_clases(self):
        self.assertNotContains(self.client.get("/cursos/"), "¿Quieres clases ya?")

    def test_sitemap_y_enlaces(self):
        self.assertContains(self.client.get("/sitemap.xml"), self.url)
        self.assertContains(self.client.get("/guias/"), 'href="/cursos/"')

    def test_fotos_existen_y_un_curso_nuevo_sin_foto_no_falla(self):
        from django.contrib.staticfiles import finders
        for c in Curso.objects.all():
            for ruta in (c.foto, c.foto_proyecto):
                self.assertTrue(finders.find(ruta), ruta)
        nuevo = Curso.objects.create(nombre="Bordado", slug="bordado", gancho="x", aprenderas="a", temario="# M\nclase", proyecto="p")
        self.assertEqual(self.client.get(nuevo.get_absolute_url()).status_code, 200)
        self.assertContains(self.client.get("/cursos/"), "Bordado")
