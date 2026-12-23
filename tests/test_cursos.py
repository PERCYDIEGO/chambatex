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


class ClasesPresencialesTests(TestCase):
    """Percy 14-12-2026: 2 horas (introducción) y 5 horas (con requisito). Nada de fecha, lugar ni precio inventado."""

    def setUp(self):
        cache.clear()
        self.dos = Curso.objects.get(slug="saca-tu-marca-primeros-pasos")
        self.cinco = Curso.objects.get(slug="saca-tu-marca-a-producir")

    def test_los_minutos_suman_la_duracion(self):
        for c, minutos in ((self.dos, 120), (self.cinco, 300)):
            self.assertEqual(c.duracion_min, minutos)
            self.assertEqual(sum(int(m["dura"].split()[0]) for m in c.modulos), minutos, c.slug)

    def test_salen_primero_en_cursos_y_en_la_portada(self):
        for ruta in ("/", "/cursos/"):
            r = self.client.get(ruta)
            for c in (self.dos, self.cinco):
                self.assertContains(r, c.get_absolute_url())
        html = self.client.get("/cursos/").content.decode()
        self.assertLess(html.index(self.cinco.get_absolute_url()), html.index("/cursos/aprende-a-coser/"))
        self.assertContains(self.client.get("/guias/"), 'title="Cursos"')  # en el menú principal

    def test_lo_que_falta_se_dice_y_no_se_inventa(self):
        r = self.client.get(self.dos.get_absolute_url())
        self.assertNotContains(r, "Falta definir")  # el público no ve la lista de pendientes
        self.assertNotContains(r, "S/ 0")
        for texto in ("¿Te suena?", "Sales con esto listo", "¿Tengo que saber coser?"):
            self.assertContains(r, texto)
        html = r.content.decode()  # primero qué gana, después el formulario
        self.assertLess(html.index('id="h-suena"'), html.index('id="avisame"'))
        self.assertNotContains(r, "¿Esta clase es para ti?")

    def test_con_datos_los_muestra_y_una_fecha_pasada_no(self):
        Curso.objects.filter(pk=self.dos.pk).update(inicio=timezone.now() + timedelta(days=9), lugar="Galería de prueba", precio=40, cupos=12, docente="Docente de prueba")
        r = self.client.get(self.dos.get_absolute_url())
        for t in ("Próxima clase", "Galería de prueba", "S/ 40.00", "hasta 12 personas", "La dicta Docente de prueba"):
            self.assertContains(r, t)
        self.assertNotContains(r, "Falta definir")
        self.assertNotContains(r, 'name="horario"')  # ya hay fecha: no se pregunta
        Curso.objects.filter(pk=self.dos.pk).update(inicio=timezone.now() - timedelta(days=1))
        self.assertContains(self.client.get(self.dos.get_absolute_url()), "Anotarte es gratis")

    def test_la_de_5_horas_explica_el_requisito_sin_bloquear(self):
        r = self.client.get(self.cinco.get_absolute_url())
        self.assertContains(r, "¿Esta clase es para ti?")
        self.assertContains(r, self.dos.get_absolute_url())
        self.assertContains(r, "Avísame cuando abra")
        Curso.objects.filter(pk=self.dos.pk).update(activo=False)
        self.assertNotContains(self.client.get(self.cinco.get_absolute_url()), self.dos.get_absolute_url())

    def test_guarda_dia_y_zona_y_un_valor_raro_no_impide_anotarse(self):
        from directorio.models import Zona
        zona = Zona.objects.filter(activo=True).first()
        url = self.dos.get_absolute_url()
        self.client.post(url, {"celular": "987654321", "horario": "sabado", "zona": zona.pk})
        i = InteresCurso.objects.get()
        self.assertEqual((i.horario, i.zona), ("sabado", zona))
        self.client_class().post(url, {"celular": "987654321", "horario": "domingo"})  # otro navegador no lo pisa
        i.refresh_from_db()
        self.assertEqual(i.horario, "sabado")
        self.client_class().post(url, {"celular": "987654322", "horario": "marte", "zona": "x"})
        self.assertEqual(InteresCurso.objects.get(celular="987654322").horario, "")

    def test_con_cuenta_tambien_guarda_la_preferencia(self):
        u = Usuario.objects.create_user("987111222", "Rosa", "clave-larga-123", rol="cliente")
        self.client.force_login(u)
        r = self.client.post(self.cinco.get_absolute_url(), {"horario": "domingo"}, follow=True)
        self.assertContains(r, "Anotamos: <b>Domingo</b>")
        self.client.logout(); self.client.force_login(u)  # desde otro aparato lo ve igual y puede cambiarlo
        self.client.post(self.cinco.get_absolute_url(), {"horario": "sabado"})
        self.assertEqual(InteresCurso.objects.get().horario, "sabado")
        self.client.post(self.cinco.get_absolute_url(), {"horario": "domingo"})
        self.assertEqual(InteresCurso.objects.get().horario, "domingo")
        self.assertContains(self.client.get("/para-ti/"), "¿Quieres sacar tu marca de ropa?")

    def test_los_otros_cursos_no_preguntan_dia_ni_zona(self):
        url = "/cursos/aprende-a-coser/"
        self.assertNotContains(self.client.get(url), 'name="horario"')
        self.client.post(url, {"celular": "987654321", "horario": "sabado"})
        self.assertEqual(InteresCurso.objects.get().horario, "")

    def test_quien_ya_fue_avisado_y_se_anota_otra_vez_vuelve_a_pendientes(self):
        i = InteresCurso.objects.create(curso=self.dos, celular="987654321", avisado=timezone.now() - timedelta(days=5))
        self.client.post(self.dos.get_absolute_url(), {"celular": "987654321", "horario": "sabado"})
        i.refresh_from_db()
        self.assertEqual((i.avisado, i.horario), (None, "sabado"))
        self.client.post(self.dos.get_absolute_url(), {"accion": "quitar"})  # no la creó él: no la borra
        self.assertEqual(InteresCurso.objects.count(), 1)

    def test_casos_raros_del_admin(self):
        from django.core.exceptions import ValidationError
        self.dos.duracion_min = None
        with self.assertRaises(ValidationError):
            self.dos.full_clean()
        self.assertEqual([Curso(duracion_min=m).horas_n for m in (120, 90, 75, 600, 630)], ["2", "1.5", "1.25", "10", "10.5"])
        Curso.objects.filter(pk=self.dos.pk).update(activo=False)
        self.assertNotContains(self.client.get("/cursos/"), "la de 2 horas")  # no manda a una clase oculta
        Curso.objects.filter(pk=self.cinco.pk).update(precio=0, cupos=1)
        r = self.client.get(self.cinco.get_absolute_url())
        self.assertContains(r, "Gratis")
        self.assertContains(r, "hasta 1 persona<")


class CandadoTests(TestCase):
    """14-12-2026: el público ve los cursos con candado; el admin los ve completos."""

    def setUp(self):
        from cuentas.models import Usuario
        self.curso = Curso.objects.filter(activo=True, presencial=False).first()
        self.admin = Usuario.objects.create_superuser(celular="900000001", password="x12345678")

    def test_publico_no_recibe_el_detalle_de_las_clases(self):
        r = self.client.get(self.curso.get_absolute_url())
        self.assertContains(r, "Abre pronto")
        self.assertContains(r, "ph-lock-simple")
        self.assertNotContains(r, "Qué aprenderás")
        for m in self.curso.modulos:
            self.assertContains(r, m["titulo"])
            for clase in m["clases"]:
                if clase != self.curso.muestra_titulo:  # la lección gratis sí se muestra
                    self.assertNotContains(r, clase)

    def test_admin_lo_ve_completo(self):
        self.client.force_login(self.admin)
        r = self.client.get(self.curso.get_absolute_url())
        self.assertContains(r, "Qué aprenderás")
        for m in self.curso.modulos:
            for clase in m["clases"]:
                self.assertContains(r, clase)

    def test_menu_con_candado_solo_para_el_publico(self):
        self.assertContains(self.client.get("/cursos/"), "abre pronto")
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get("/cursos/"), "(abre pronto)")


class FichaSinAnuncioTests(TestCase):
    def test_sin_anuncios_muestra_la_hora_de_creacion(self):
        from directorio.models import Perfil
        p = Perfil.objects.filter(tipo="taller", ultimo_anuncio__isnull=True).first()
        if p is None:
            self.skipTest("no hay ficha sin anuncio en la base de prueba")
        m = p.ultimo_anuncio_momento
        if p.enlaces_vista or p.avisos.exists():
            self.skipTest("la ficha tiene anuncios")
        self.assertEqual(m["etiqueta"], "Ficha creada")
        self.assertTrue(m["hora"])


class LeccionGratisTests(TestCase):
    def setUp(self):
        self.c = Curso.objects.get(slug="aprende-a-coser")

    def test_la_primera_leccion_es_publica(self):
        self.assertTrue(self.c.muestra.strip())
        r = self.client.get(f"/cursos/{self.c.slug}/muestra/")
        self.assertContains(r, "Lección gratis")
        self.assertContains(r, "Seguridad en 5 reglas")
        self.assertContains(r, "Avísame cuando abra")

    def test_el_detalle_ofrece_la_gratis_pero_no_las_demas_clases(self):
        r = self.client.get(self.c.get_absolute_url())
        self.assertContains(r, "Ver la lección gratis")
        self.assertNotContains(r, "Cómo enhebrar")  # una clase bloqueada no sale en el HTML público

    def test_curso_sin_muestra_redirige(self):
        otro = Curso.objects.exclude(slug="aprende-a-coser").filter(muestra="").first()
        r = self.client.get(f"/cursos/{otro.slug}/muestra/")
        self.assertEqual(r.status_code, 302)

    def test_el_texto_se_escapa(self):
        from sitio.views_cursos import _bloques
        b = _bloques("## T\n<script>x</script>\n- uno\n- dos\n1. a\n2. b")
        self.assertEqual([x["t"] for x in b], ["h", "p", "ul", "ol"])
