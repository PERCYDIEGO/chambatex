"""Pruebas de las reglas que no se pueden romper al mejorar la web.
Correr: .venv\\Scripts\\python.exe manage.py test
"""
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.test import TestCase as _TestCase, override_settings
from django.urls import reverse
from PIL import Image

from avisos import servicios as avisos_srv
from avisos.models import Aviso, Pago, Plan
from comunidad.models import Post, Respuesta
from cuentas.models import CodigoIngreso, Usuario, hash_celular
from directorio import servicios as dir_srv
from directorio.models import Perfil, Prenda, Zona
from resenas import servicios as res_srv
from sitio.templatetags.chambatex import soles


class TestCase(_TestCase):
    """Cada prueba empieza con la caché vacía (límites de intentos, conteos)."""
    def _pre_setup(self):
        super()._pre_setup()
        cache.clear()


def imagen(nombre="captura.png"):
    buf = BytesIO()
    img = Image.new("RGB", (40, 40), "red")
    img.save(buf, "PNG")
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")


class Base(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
        self.beto = Usuario.objects.create_user("912345678", "Beto Maquinista", rol="maquinista", celular_verificado=True)
        self.zona = Zona.objects.get(slug="gamarra")
        self.taller = Perfil.objects.create(tipo="taller", nombre="Taller Ana", dueno=self.ana, zona=self.zona)


class FormatoTests(TestCase):
    def test_soles_como_en_peru(self):
        self.assertEqual(soles(1500), "S/ 1,500.00")
        self.assertEqual(soles("0.35"), "S/ 0.35")


class IngresoTests(TestCase):
    def test_codigo_correcto_y_un_solo_uso(self):
        c, codigo = CodigoIngreso.nuevo("987654321")
        self.assertFalse(c.comprobar("000000" if codigo != "000000" else "111111"))
        self.assertTrue(c.comprobar(codigo))
        self.assertFalse(c.comprobar(codigo))

    def test_maximo_de_intentos(self):
        c, codigo = CodigoIngreso.nuevo("987654321")
        for _ in range(CodigoIngreso.MAX_INTENTOS):
            c.comprobar("999999" if codigo != "999999" else "888888")
        self.assertFalse(c.comprobar(codigo))

    def test_flujo_completo_crea_usuario_verificado(self):
        self.client.post(reverse("cuentas:entrar"), {"celular": "955 111 222"})
        codigo = self.client.session["ingreso_codigo_dev"]
        sin_aceptar = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Nuevo", "rol": "taller"})
        self.assertContains(sin_aceptar, "política de privacidad")
        r = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Nuevo", "rol": "taller", "acepto": "on"})
        self.assertEqual(r.status_code, 302)
        u = Usuario.objects.get(celular="955111222")
        self.assertTrue(u.celular_verificado)
        self.assertIsNotNone(u.acepto_privacidad)

    def test_bienvenida_crea_ficha_segun_rol(self):
        """Todos los roles que tienen ficha crean su ficha al registrarse."""
        from cuentas.models import Usuario as Usu
        roles = ["taller", "maquinista", "proveedor", "tienda"]
        for i, rol in enumerate(roles):
            cel = "97001%d001" % (i + 1)
            self.client.post(reverse("cuentas:entrar"), {"celular": cel})
            codigo = self.client.session["ingreso_codigo_dev"]
            self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Prueba", "rol": rol, "acepto": "on"})
            self.client.get(reverse("cuentas:bienvenida"))
            resp = self.client.post(reverse("cuentas:bienvenida"), {"nombre": "Prueba", "rol": rol})
            self.assertEqual(resp.status_code, 302, rol)
            u = Usu.objects.get(celular=cel)
            self.assertEqual(u.rol, rol)
            perfil = Perfil.objects.get(dueno=u)
            self.assertEqual(perfil.tipo, rol)
            self.assertTrue(perfil.tiene_dueno)

    def test_marca_no_crea_ficha(self):
        self._registro_celda("970022001", "Aceros", "marca")

    def test_cliente_no_crea_ficha(self):
        self._registro_celda("970022002", "Cliente X", "cliente")

    def _registro_celda(self, cel, nombre, rol):
        from cuentas.models import Usuario as Usu
        self.client.post(reverse("cuentas:entrar"), {"celular": cel})
        codigo = self.client.session["ingreso_codigo_dev"]
        self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": nombre, "rol": rol, "acepto": "on"})
        self.client.get(reverse("cuentas:bienvenida"))
        self.client.post(reverse("cuentas:bienvenida"), {"nombre": nombre, "rol": rol})
        self.assertFalse(Perfil.objects.filter(dueno=Usu.objects.get(celular=cel)).exists())

    def test_no_delata_si_el_celular_existe(self):
        Usuario.objects.create_user("944000111", "Ya existe")
        self.client.post(reverse("cuentas:entrar"), {"celular": "944000111"})
        existente = self.client.get(reverse("cuentas:codigo")).content.decode()
        self.client.post(reverse("cuentas:entrar"), {"celular": "944000222"})
        nuevo = self.client.get(reverse("cuentas:codigo")).content.decode()
        self.assertEqual(existente.count("name=\"nombre\""), nuevo.count("name=\"nombre\""))

    def test_x_forwarded_for_no_salta_el_limite(self):
        for i in range(10):
            self.client.post(reverse("cuentas:entrar"), {"celular": f"95000{i:04d}"}, HTTP_X_FORWARDED_FOR=f"1.1.1.{i}")
        r = self.client.post(reverse("cuentas:entrar"), {"celular": "950009999"}, HTTP_X_FORWARDED_FOR="9.9.9.9")
        self.assertContains(r, "Pediste muchos códigos")


class ResenaTests(Base):
    def test_promedio_y_orden_bayesiano(self):
        res_srv.guardar(self.taller, self.beto, "Trabajé ahí como maquinista", [5, 5, 5, 5], "Pagan puntual y el trato es bueno siempre.")
        res_srv.recalcular(self.taller.pk)
        self.taller.refresh_from_db()
        self.assertEqual(self.taller.num_resenas, 1)
        self.assertEqual(self.taller.promedio, Decimal("5.00"))
        self.assertLess(self.taller.puntaje_orden, 5)  # una sola reseña no gana a muchas buenas

    def test_no_puede_calificarse_a_si_mismo(self):
        self.assertIsNotNone(res_srv.puede_resenar(self.ana, self.taller))
        self.assertIsNone(res_srv.puede_resenar(self.beto, self.taller))

    def test_una_resena_por_persona_se_actualiza(self):
        res_srv.guardar(self.taller, self.beto, "x", [3, 3, 3, 3], "Primera versión de la reseña, bastante larga.")
        _, nueva = res_srv.guardar(self.taller, self.beto, "x", [4, 4, 4, 4], "Segunda versión de la reseña, bastante larga.")
        self.assertFalse(nueva)
        self.assertEqual(self.taller.resenas.count(), 1)

    def test_tres_reportes_la_mandan_a_revision(self):
        r, _ = res_srv.guardar(self.taller, self.beto, "x", [1, 1, 1, 1], "Reseña que otros consideran falsa y reportan.")
        for i in range(3):
            u = Usuario.objects.create_user(f"90000010{i}", f"U{i}")
            res_srv.reportar(r, u, "falsa")
        r.refresh_from_db()
        self.assertEqual(r.estado, "revision")

    def test_pantalla_resena_y_deshacer(self):
        self.client.force_login(self.beto)
        url = reverse("resenas:escribir", args=["talleres", self.taller.slug])
        r = self.client.post(url, {"relacion": "Trabajé ahí como maquinista", "p1": 5, "p2": 4, "p3": 5, "p4": 5, "texto": "corto"})
        self.assertContains(r, "al menos 30 letras")  # el error sale junto al campo
        self.client.post(url, {"relacion": "Trabajé ahí como maquinista", "p1": 5, "p2": 4, "p3": 5, "p4": 5,
                               "texto": "Muy buen taller, pagan cada sábado y explican bien."})
        resena = self.taller.resenas.get()
        self.client.post(reverse("resenas:deshacer", args=[resena.pk]))
        self.assertFalse(self.taller.resenas.exists())


class PlanesTests(Base):
    def test_un_aviso_gratis_y_luego_pide_plan(self):
        avisos_srv.publicar(self.ana, tipo="personal", titulo="Busco rectista", detalle="Detalle")
        self.assertFalse(avisos_srv.cupo(self.ana).puede)
        with self.assertRaises(PermissionError):
            avisos_srv.publicar(self.ana, tipo="personal", titulo="Otro", detalle="Detalle")

    def test_pago_aprobado_da_20_avisos(self):
        plan = Plan.objects.get(codigo="20-avisos")
        pago = Pago.objects.create(usuario=self.ana, plan=plan, monto=plan.precio, captura=imagen())
        self.assertTrue(pago.captura.name.endswith(".webp"))  # la captura se limpia
        avisos_srv.aprobar_pago(pago)
        avisos_srv.aprobar_pago(pago)  # aprobar dos veces no duplica
        self.assertEqual(self.ana.suscripciones.count(), 1)
        for i in range(20):
            avisos_srv.publicar(self.ana, tipo="personal", titulo=f"Aviso {i}", detalle="d")
        # se gastaron los 20; queda el gratis
        avisos_srv.publicar(self.ana, tipo="personal", titulo="Gratis", detalle="d")
        self.assertFalse(avisos_srv.cupo(self.ana).puede)
        self.assertEqual(Aviso.objects.filter(autor=self.ana).count(), 21)

    def test_ilimitado_no_descuenta(self):
        plan = Plan.objects.get(codigo="ilimitado")
        avisos_srv.aprobar_pago(Pago.objects.create(usuario=self.ana, plan=plan, monto=plan.precio, captura=imagen()))
        for i in range(30):
            avisos_srv.publicar(self.ana, tipo="personal", titulo=f"A{i}", detalle="d")
        self.assertTrue(avisos_srv.cupo(self.ana).puede)
        self.taller.refresh_from_db()
        self.assertTrue(self.taller.destacado)


class ReclamoTests(TestCase):
    def test_celular_igual_aprueba_al_instante(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller importado", origen="importado", celular_huella=hash_celular("987000111"))
        dueno = Usuario.objects.create_user("987000111", "Dueño real", celular_verificado=True)
        r = dir_srv.reclamar(p, dueno)
        p.refresh_from_db()
        self.assertEqual(r.estado, "aprobado")
        self.assertEqual(p.dueno, dueno)

    def test_celular_distinto_queda_pendiente(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller importado", origen="importado", celular_huella=hash_celular("987000111"))
        otro = Usuario.objects.create_user("987000222", "Otro", celular_verificado=True)
        self.assertEqual(dir_srv.reclamar(p, otro).estado, "pendiente")
        self.assertIsNone(Perfil.objects.get(pk=p.pk).dueno)

    def test_ficha_importada_no_muestra_nombre_ni_contacto(self):
        p = Perfil.objects.create(tipo="taller", nombre="María Pérez", origen="importado", zona=Zona.objects.get(slug="ate"))
        p.prendas.set(Prenda.objects.filter(slug="polos"))
        r = self.client.get(p.get_absolute_url())
        self.assertNotContains(r, "María Pérez")
        self.assertContains(r, "Taller de polos en Ate")
        self.assertNotContains(r, "wa.me/51")


class DirectorioTests(Base):
    def test_filtros_y_conteo(self):
        url = reverse("directorio:explorar", args=["talleres"])
        r = self.client.get(url, {"zona": "gamarra"})
        self.assertContains(r, "Taller Ana")
        self.assertContains(r, "Zona: Gamarra")  # el filtro activo se ve como chip
        self.assertEqual(self.client.get(url, {"zona": "ate", "conteo": 1}).json()["n"], 0)

    def test_celular_nunca_en_el_html_y_contacto_con_cuenta(self):
        self.assertNotContains(self.client.get(self.taller.get_absolute_url()), "987654321")
        url = reverse("directorio:contactar_perfil", args=[self.taller.pk])
        self.assertIn("/cuenta/entrar/", self.client.get(url)["Location"])
        self.client.force_login(self.beto)
        self.assertNotContains(self.client.get(self.taller.get_absolute_url()), "987654321")
        r = self.client.get(url)
        self.assertTrue(r["Location"].startswith("https://wa.me/51987654321"))
        self.assertEqual(self.taller.contactos.count(), 1)

    def test_captura_de_pago_es_privada(self):
        plan = Plan.objects.get(codigo="20-avisos")
        pago = Pago.objects.create(usuario=self.ana, plan=plan, monto=plan.precio, captura=imagen())
        self.assertTrue(pago.captura.url.startswith("/privado/"))
        self.assertEqual(self.client.get(pago.captura.url).status_code, 302)  # sin sesión de equipo: al login
        self.client.force_login(self.beto)
        self.assertEqual(self.client.get(pago.captura.url).status_code, 302)  # usuario común tampoco
        admin = Usuario.objects.create_superuser("999000999", password="clave-larga-segura-123")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(pago.captura.url).status_code, 200)

    def test_sitemap_y_robots(self):
        self.assertContains(self.client.get("/sitemap.xml"), self.taller.slug)
        self.assertContains(self.client.get("/robots.txt"), "Sitemap:")


class ComunidadTests(Base):
    def test_votar_no_redirige_afuera(self):
        post = Post.objects.create(autor=self.ana, tipo="pregunta", titulo="Hola")
        self.client.force_login(self.beto)
        r = self.client.post(reverse("comunidad:votar", args=[post.pk]), {"volver": "https://malo.com/"})
        self.assertFalse(r["Location"].startswith("https://malo.com"))
        post.refresh_from_db()
        self.assertEqual(post.votos, 1)
        self.client.post(reverse("comunidad:votar", args=[post.pk]))
        post.refresh_from_db()
        self.assertEqual(post.votos, 0)

    def test_rango_de_precios(self):
        post = Post.objects.create(autor=self.ana, tipo="cotizacion", titulo="Polos", prenda=Prenda.objects.first(), cantidad=100)
        for i, precio in enumerate(["2.40", "2.60", "2.80", "3.20"]):
            u = Usuario.objects.create_user(f"91111110{i}", f"T{i}")
            Respuesta.objects.create(post=post, autor=u, texto="Mi precio", precio_unitario=Decimal(precio))
        rango = post.precio_referencia()
        self.assertEqual(rango["n"], 4)
        self.assertLess(rango["desde"], rango["hasta"])


@override_settings(MODO_PRUEBA=True, OTP_MOSTRAR_EN_PANTALLA=True)
class ModoPruebaTests(TestCase):
    """Lanzamiento sin SMS: el código se ve en pantalla, así que nada puede depender de que el celular sea de esa persona."""

    def entrar(self, cel):
        self.client.post(reverse("cuentas:entrar"), {"celular": cel})
        codigo = self.client.session["ingreso_codigo_dev"]
        self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Prueba", "acepto": "on"})
        return Usuario.objects.get(celular=cel)

    def test_cuenta_queda_sin_verificar_y_no_reclama_sola(self):
        p = Perfil.objects.create(tipo="taller", nombre="Importado", origen="importado", celular_huella=hash_celular("987000333"))
        u = self.entrar("987000333")
        self.assertFalse(u.celular_verificado)
        self.assertEqual(dir_srv.reclamar(p, u).estado, "pendiente")

    def test_puede_resenar_y_se_marca_sin_verificar(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller X", dueno=Usuario.objects.create_user("911222333", "Dueño"))
        u = self.entrar("944555666")
        self.assertIsNone(res_srv.puede_resenar(u, p))
        res_srv.guardar(p, u, "x", [4, 4, 4, 4], "Reseña de prueba con texto suficiente para pasar.")
        res_srv.recalcular(p.pk)
        self.assertContains(self.client.get(p.get_absolute_url()), "Celular sin verificar")

    def test_google_no_indexa(self):
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /")
        self.assertContains(self.client.get("/"), "noindex,nofollow")


class ChambaTexCouncilTests(TestCase):
    """Reglas que salieron del council del 11-11-2026."""

    def _entrar(self, cel, **datos):
        self.client.post(reverse("cuentas:entrar"), {"celular": cel})
        codigo = self.client.session["ingreso_codigo_dev"]
        return self.client.post(reverse("cuentas:codigo") + "?next=/avisos/", {"codigo": codigo, "acepto": "on", **datos})

    def test_cuenta_nueva_sin_datos_pasa_por_bienvenida(self):
        r = self._entrar("955333444")
        self.assertTrue(r["Location"].startswith("/cuenta/bienvenida/"))
        r = self.client.post(r["Location"], {"nombre": "Rosa", "rol": "maquinista"})
        self.assertEqual(r["Location"], "/avisos/")
        u = Usuario.objects.get(celular="955333444")
        self.assertEqual((u.nombre, u.rol), ("Rosa", "maquinista"))

    def test_cuenta_existente_no_pasa_por_bienvenida(self):
        Usuario.objects.create_user("955333555", "Ya existe")
        self.assertEqual(self._entrar("955333555")["Location"], "/avisos/")

    def test_ficha_importada_vacia_no_se_indexa_ni_va_al_sitemap(self):
        vacia = Perfil.objects.create(tipo="taller", nombre="X", origen="importado", zona=Zona.objects.get(slug="ate"))
        vacia.prendas.set(Prenda.objects.filter(slug="polos"))
        con_texto = Perfil.objects.create(tipo="taller", nombre="Y", origen="importado", zona=Zona.objects.get(slug="ate"),
                                          descripcion="Hacemos polos y poleras.")
        con_texto.prendas.set(Prenda.objects.filter(slug="polos"))
        self.assertContains(self.client.get(vacia.get_absolute_url()), "noindex")
        self.assertNotContains(self.client.get(con_texto.get_absolute_url()), "noindex")
        mapa = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn(vacia.get_absolute_url(), mapa)
        self.assertIn(con_texto.get_absolute_url(), mapa)

    def test_eslogan_y_vista_previa_para_whatsapp(self):
        r = self.client.get("/")
        self.assertContains(r, "La chamba textil, al toque")
        self.assertContains(r, 'property="og:image"')
        self.assertContains(r, 'rel="canonical" href="http://testserver/"')

    def test_tono_solo_en_la_gama_de_la_marca(self):
        from sitio.templatetags.chambatex import tono
        self.assertTrue(all(205 <= tono(t) <= 250 for t in ("a", "taller-x", "Rosa Pérez", "", "zzzzzzzzzz")))


class PortadaEInformacionTest(TestCase):
    """La web concentra toda la información del rubro: portada hub, precios, guías, zonas y tiendas."""

    def test_portada_reparte_a_cada_publico(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        for texto in ["Busco trabajo", "Busco taller", "Busco servicio", "Publicar aviso", "/talleres/?personal=1"]:
            self.assertContains(r, texto)

    def test_buscador_lleva_a_la_seccion_con_resultados(self):
        from directorio.models import Rubro
        t = Perfil.objects.create(tipo="tienda", nombre="Telas Norte", zona=Zona.objects.first())
        t.rubros.set(Rubro.objects.filter(slug="telas"))
        r = self.client.get("/buscar/", {"q": "telas norte"})
        self.assertRedirects(r, "/tiendas/?q=telas+norte", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/buscar/"), "/talleres/", fetch_redirect_response=False)

    def test_tiendas_tienen_su_seccion_y_filtro(self):
        from directorio.models import Rubro
        t = Perfil.objects.create(tipo="tienda", nombre="Máquinas Sur", zona=Zona.objects.first())
        t.rubros.set(Rubro.objects.filter(slug="maquinas-de-coser"))
        r = self.client.get("/tiendas/", {"rubro": "maquinas-de-coser"})
        self.assertContains(r, "Máquinas Sur")
        self.assertContains(self.client.get(t.get_absolute_url()), "Máquinas de coser")

    def test_precios_muestran_soles_y_marcan_ejemplos(self):
        from guia.models import PrecioReferencia
        PrecioReferencia.objects.create(categoria="confeccion", concepto="Polo básico", desde=Decimal("2.4"), hasta=Decimal("1500"), origen="demo")
        r = self.client.get("/precios/")
        self.assertContains(r, "S/ 2.40")
        self.assertContains(r, "S/ 1,500.00")
        self.assertContains(r, "Ejemplo")

    def test_guias_iniciales_y_cuerpo_seguro(self):
        from guia.models import Articulo
        self.assertTrue(Articulo.objects.filter(categoria="normativa").exists())
        a = Articulo.objects.create(categoria="guia", titulo="Prueba", resumen="r", cuerpo="## Título\n\n- uno\n- dos\n\n<script>x</script>")
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, "<h2>Título</h2>", html=False)
        self.assertContains(r, "<li>uno</li>", html=False)
        self.assertNotContains(r, "<script>x</script>")
        a.publicado = False
        a.save()
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 404)

    def test_zonas_cuentan_fichas(self):
        z = Zona.objects.get(slug="gamarra")
        Perfil.objects.create(tipo="taller", nombre="Taller Z", zona=z)
        r = self.client.get("/zonas/")
        self.assertContains(r, "/talleres/?zona=gamarra")

    def test_cliente_no_tiene_ficha(self):
        u = Usuario.objects.create_user("955555555", "Clara Cliente", rol="cliente", celular_verificado=True)
        self.assertFalse(u.tiene_ficha_propia)
        self.client.force_login(u)
        self.assertRedirects(self.client.get(reverse("directorio:mi_ficha")), reverse("avisos:lista"), fetch_redirect_response=False)
        self.assertEqual(Aviso.TIPOS_POR_ROL["cliente"], [Aviso.Tipo.TALLER])


class CotizacionFormTest(TestCase):
    def test_cotizar_marca_prenda_y_cantidad_como_obligatorias(self):
        from comunidad.views import PostForm
        f = PostForm(initial={"tipo": "cotizacion"})
        self.assertTrue(f.fields["prenda"].required and f.fields["cantidad"].required)
        self.assertFalse(PostForm(initial={"tipo": "pregunta"}).fields["prenda"].required)


@override_settings(ALLOWED_HOSTS=["*"])
class PublicarAvisoWebTest(TestCase):
    """Bug encontrado por la prueba en navegador (16-11-2026): publicar desde la web daba error 500."""
    def test_publicar_aviso_desde_la_web(self):
        u = Usuario.objects.create_user("955000120", "Taller Web", celular_verificado=True)
        self.client.force_login(u)
        r = self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Se necesita remalladora",
                                                "detalle": "Pago semanal, trabajo seguido todo el año.",
                                                "pago": "S/ 0.35", "zona": Zona.objects.first().pk})
        self.assertRedirects(r, "/avisos/?mios=1", fetch_redirect_response=False)
        self.assertTrue(Aviso.objects.filter(autor=u, titulo="Se necesita remalladora").exists())


class ImportarHipertexTests(TestCase):
    """La sincronización con el buscador de Hipertex: privacidad y que no pise al equipo."""

    def importar(self, filas):
        import json
        import tempfile
        from pathlib import Path
        from django.core.management import call_command
        ruta = Path(tempfile.mkdtemp()) / "hipertex.json"
        ruta.write_text(json.dumps(filas), encoding="utf-8")
        call_command("importar_hipertex", archivo=str(ruta), stdout=__import__("io").StringIO())

    FILA = {"tipo": "taller", "clave": "tel:987111222", "tel": "987111222", "zona": "Gamarra", "prendas": ["polos"],
            "maquinas": ["Recta"], "servicios": [], "busca_personal": True, "anuncios": 3, "ultimo": "2026-11-10",
            "redes": ["facebook", "tiktok"]}

    def test_no_guarda_celular_ni_clave_en_claro(self):
        self.importar([self.FILA])
        p = Perfil.objects.get(origen="importado")
        self.assertNotIn("987111222", p.origen_ref + p.nombre + p.slug + p.descripcion)
        self.assertEqual(p.celular_huella, hash_celular("987111222"))

    def test_actividad_y_busca_personal(self):
        self.importar([self.FILA])
        p = Perfil.objects.get(origen="importado")
        self.assertEqual((p.anuncios, str(p.ultimo_anuncio), p.redes), (3, "2026-11-10", "facebook,tiktok"))
        self.assertEqual(list(p.busca_personal.values_list("slug", flat=True)), ["rectista"])
        r = self.client.get(p.get_absolute_url())
        self.assertContains(r, "Visto en varios anuncios de Facebook y TikTok")
        self.assertNotContains(r, "10 de noviembre")  # la fecha exacta permitiría ubicar el post

    def test_no_duplica_y_respeta_lo_oculto_por_el_equipo(self):
        self.importar([self.FILA])
        Perfil.objects.filter(origen="importado").update(activo=False)  # el equipo la ocultó desde el admin
        self.importar([self.FILA])
        self.assertEqual(Perfil.objects.filter(origen="importado").count(), 1)
        self.assertFalse(Perfil.objects.get(origen="importado").activo)

    def fila(self, n):
        return {**self.FILA, "clave": f"tel:98733{n:04d}", "tel": f"98733{n:04d}"}

    def test_oculta_las_que_ya_no_estan_en_el_buscador(self):
        self.importar([self.fila(n) for n in range(10)])
        self.importar([self.fila(n) for n in range(1, 10)])  # la 0 ya no sale
        self.assertEqual(Perfil.objects.filter(origen="importado", activo=True).count(), 9)

    def test_reaparece_y_vuelve_a_mostrarse(self):
        self.importar([self.fila(n) for n in range(10)])
        self.importar([self.fila(n) for n in range(1, 10)])
        self.importar([self.fila(n) for n in range(10)])  # la 0 volvió a salir en el buscador
        self.assertEqual(Perfil.objects.filter(origen="importado", activo=True).count(), 10)

    def test_exportacion_a_medias_no_oculta_nada(self):
        self.importar([self.fila(n) for n in range(10)])
        self.importar([self.fila(0)])
        self.assertEqual(Perfil.objects.filter(origen="importado", activo=True).count(), 10)


class ResenaBorradaTests(Base):
    def test_al_borrar_la_cuenta_del_autor_la_ficha_actualiza_sus_estrellas(self):
        from resenas.models import Resena
        with self.captureOnCommitCallbacks(execute=True):
            Resena.objects.create(perfil=self.taller, autor=self.beto, relacion="Trabajé ahí", p1=5, p2=5, p3=5, p4=5,
                                  texto="Muy buen taller, pagan puntual y el trato es bueno.", estado="publicada")
            res_srv.recalcular(self.taller.pk)
        self.taller.refresh_from_db()
        self.assertEqual(self.taller.num_resenas, 1)
        with self.captureOnCommitCallbacks(execute=True):
            self.beto.delete()
        self.taller.refresh_from_db()
        self.assertEqual(self.taller.num_resenas, 0)


class BuscadorSinResultadosTests(TestCase):
    def test_sin_resultados_lleva_a_la_seccion_de_la_palabra(self):
        for q, ruta in (("tela jersey", "/tiendas/"), ("rectista", "/maquinistas/"), ("xyzw", "/talleres/")):
            r = self.client.get("/buscar/", {"q": q})
            self.assertTrue(r["Location"].startswith(ruta), (q, r["Location"]))


class EnlacesAnunciosTests(TestCase):
    """La ficha importada enlaza a sus anuncios públicos para comprobarla; nunca a grupos de WhatsApp."""
    def test_solo_enlaces_publicos(self):
        from directorio.management.commands.importar_hipertex import enlaces_validos
        lista = [{"url": "https://chat.whatsapp.com/ABCdef123", "fecha": "2026-11-10"},
                 {"url": "https://www.facebook.com/groups/costureros/posts/123456/", "fecha": "2026-11-12"},
                 {"url": "https://www.tiktok.com/@taller.x/video/7697307594695789844", "fecha": "malo"},
                 {"url": "javascript:alert(1)"}]
        salida = enlaces_validos(lista)
        self.assertEqual([e["red"] for e in salida], ["facebook", "tiktok"])
        self.assertEqual(salida[1]["fecha"], "")

    def test_ficha_muestra_enlace_y_no_al_reclamar(self):
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        p = Perfil.objects.create(tipo="taller", nombre="Taller importado", origen="importado", zona=zona,
                                  enlaces=[{"url": "https://www.facebook.com/groups/costureros/posts/123456/",
                                            "red": "facebook", "fecha": "2026-11-12"}])
        p.prendas.add(Prenda.objects.first() or Prenda.objects.create(nombre="Polos", slug="polos"))
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn('href="https://www.facebook.com/groups/costureros/posts/123456/"', html)
        self.assertIn("Compruébalo en sus anuncios", html)
        self.assertIn('rel="noopener nofollow ugc external"', html)
