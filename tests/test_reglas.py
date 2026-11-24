"""Pruebas de las reglas que no se pueden romper al mejorar la web.
Correr: .venv\\Scripts\\python.exe manage.py test
"""
import re
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.test import Client, TestCase as _TestCase, override_settings
from django.urls import reverse
from PIL import Image

from avisos import servicios as avisos_srv
from avisos.models import Aviso, Pago, Plan
from comunidad.models import Post, Respuesta
from cuentas.models import CodigoIngreso, Usuario, hash_celular
from directorio import servicios as dir_srv
from directorio.models import Perfil, Prenda, Zona
from resenas import servicios as res_srv
from sitio.models import Configuracion, SolicitudDatos
from sitio.politica import POLITICA_VERSION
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

    def test_flujo_con_codigo_en_pantalla_no_verifica(self):
        self.client.post(reverse("cuentas:entrar"), {"celular": "955 111 222"})
        codigo = self.client.session["ingreso_codigo_dev"]
        sin_aceptar = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Nuevo", "rol": "taller"})
        self.assertContains(sin_aceptar, "política de privacidad")
        r = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Nuevo", "rol": "taller", "acepto": "on"})
        self.assertEqual(r.status_code, 302)
        u = Usuario.objects.get(celular="955111222")
        self.assertFalse(u.celular_verificado)
        self.assertIsNotNone(u.acepto_privacidad)
        self.assertEqual(u.privacidad_version, POLITICA_VERSION)

    @override_settings(MODO_PRUEBA=False, OTP_MOSTRAR_EN_PANTALLA=False)
    def test_codigo_por_sms_si_verifica(self):
        with patch("cuentas.views.sms.enviar") as enviar:
            self.client.post(reverse("cuentas:entrar"), {"celular": "955 111 223"})
            self.assertTrue(enviar.called)
            codigo = re.search(r"(\d{6})", enviar.call_args.args[1]).group(1)
        r = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Nuevo", "rol": "taller", "acepto": "on"})
        self.assertEqual(r.status_code, 302)
        u = Usuario.objects.get(celular="955111223")
        self.assertTrue(u.celular_verificado)
        self.assertEqual(u.privacidad_version, POLITICA_VERSION)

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


class PoliticaTests(TestCase):
    """La política y los términos son documentos vigentes, no borradores."""

    def test_documentos_publicados(self):
        privacidad = self.client.get(reverse("privacidad"))
        self.assertNotContains(privacidad, "Borrador")
        self.assertContains(privacidad, POLITICA_VERSION)
        self.assertContains(privacidad, "Ley 29733")
        terminos = self.client.get(reverse("terminos"))
        self.assertContains(terminos, POLITICA_VERSION)
        self.assertContains(terminos, "Términos de uso")

    def test_responsable_se_parametriza_desde_el_panel(self):
        self.assertContains(self.client.get(reverse("privacidad")), "se publican aquí en cuanto se carguen")
        conf = Configuracion.actual()
        conf.responsable_nombre = "Talleres Ejemplo S.A.C."
        conf.responsable_ruc = "20123456789"
        conf.responsable_domicilio = "Av. Siempre Viva 123, Lima"
        conf.responsable_correo = "datos@ejemplo.pe"
        conf.save()
        r = self.client.get(reverse("privacidad"))
        self.assertContains(r, "20123456789")
        self.assertContains(r, "Av. Siempre Viva 123, Lima")
        self.assertContains(r, "datos@ejemplo.pe")
        self.assertNotContains(r, "se publican aquí en cuanto se carguen")

    @override_settings(MODO_PRUEBA=False, OTP_MOSTRAR_EN_PANTALLA=True)
    def test_codigo_en_pantalla_no_bloquea_resenas_en_desarrollo(self):
        dueno = Usuario.objects.create_user("987000777", "Dueño")
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller X", dueno=dueno)
        usuario = Usuario.objects.create_user("987000888", "Sin verificar")
        self.assertFalse(usuario.celular_verificado)
        self.assertIsNone(res_srv.puede_resenar(usuario, perfil))

    def test_solicitud_de_datos_da_acuse(self):
        r = self.client.post(reverse("datos"), {"tipo": "acceso", "nombre": "Ana", "celular": "987654321",
                                                "correo": "", "detalle": "Quiero una copia de mis datos."})
        self.assertEqual(r.status_code, 302)
        solicitud = SolicitudDatos.objects.get()
        self.assertEqual(solicitud.tipo, "acceso")
        self.assertContains(self.client.get(reverse("datos")), f"#{solicitud.pk}")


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
        u = Usuario.objects.create_user("955333555", "Ya existe")
        self.client.force_login(u)  # con código en pantalla solo vuelve a entrar desde un navegador ya usado
        self.client.post(reverse("cuentas:salir"))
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
        from io import StringIO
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
        self.assertContains(r, "Publicó varios anuncios")
        self.assertNotContains(r, "en Facebook y TikTok")  # Percy 19-11-2026: la red solo la ve el admin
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
        self.assertIn("Sus anuncios", html)
        self.assertIn('rel="noopener nofollow ugc external"', html)


class TextoAnuncioTests(TestCase):
    """Percy 19-11-2026: fecha y hora, descripción del anuncio y enlace visibles; la red de origen solo para el admin."""
    def test_texto_sin_celular_ni_comentarios_y_con_saltos(self):
        from directorio.management.commands.importar_hipertex import texto_anuncio
        t = texto_anuncio("¡SE BUSCA OPERARIO(A)! Se requiere remalle en licra. Pago por operaciones. 260 prendas "
                          "Gamarra – La Victoria WhatsApp: 940 023 662 Se adjunta imagen. Lemus Carlos 17 min Yo "
                          "puedo Ver 2 respuestas")
        self.assertNotIn("940", t)
        self.assertNotIn("Lemus", t)
        self.assertNotIn("respuestas", t)
        self.assertIn("¡SE BUSCA OPERARIO(A)!\nSe requiere remalle en licra.\n", t)
        self.assertIn("\nWhatsApp: (oculto)\nSe adjunta imagen.", t)
        self.assertEqual(texto_anuncio("Taller (oculto) MellowTurtle2044 43 min Hola"), "")  # casi nada útil
        self.assertNotIn("juan", texto_anuncio("Busco costurera, escribe a juan@gmail.com o @juan.tex en SJL"))
        self.assertIn("a 20 min de la estación", texto_anuncio("Taller en Villa María a 20 min de la estación"))
        # council privacidad: cabecera «X ha publicado en GRUPO», «Sr. …», nombre junto al número y firma final
        t = texto_anuncio("Dener Yojan Calderon Chavin ha publicado en MARISCAL CÁCERES - SJL Se necesita personal "
                          "para doblar polos. Cel 987654321 Angélica Gamarra C. 912345678 (Sr. Ernesto Espino)")
        for nombre in ("Dener", "Angélica", "Ernesto", "MARISCAL"):
            self.assertNotIn(nombre, t)
        self.assertTrue(t.startswith("Se necesita personal"))
        self.assertEqual(texto_anuncio("Jesus Chavez Rafael ha publicado en ANUNCIOS DEL 5 DE MARISCAL CACERES SJL"), "")
        self.assertNotIn("Miguel", texto_anuncio("Se necesita ayudante en Gamarra. Escribir al 987654321 / Miguel Cabrera"))
        self.assertIn("La Victoria", texto_anuncio("Se busca remallador para polos. Gamarra – La Victoria"))
        # council privacidad: cabecera «X ha publicado en GRUPO», «Sr. …», nombre junto al número y firma final
        t = texto_anuncio("Dener Yojan Calderon Chavin ha publicado en MARISCAL CÁCERES - SJL Se necesita personal "
                          "para doblar polos. Cel 987654321 Angélica Gamarra C. 912345678 (Sr. Ernesto Espino)")
        for nombre in ("Dener", "Angélica", "Ernesto", "MARISCAL"):
            self.assertNotIn(nombre, t)
        self.assertTrue(t.startswith("Se necesita personal"))
        self.assertEqual(texto_anuncio("Jesus Chavez Rafael ha publicado en ANUNCIOS DEL 5 DE MARISCAL CACERES SJL"), "")
        self.assertNotIn("Miguel", texto_anuncio("Se necesita ayudante en Gamarra. Escribir al 987654321 / Miguel Cabrera"))
        self.assertIn("La Victoria", texto_anuncio("Se busca remallador para polos. Gamarra – La Victoria"))

    def test_fecha_con_hora(self):
        from directorio.management.commands.importar_hipertex import enlaces_validos
        lista = [{"url": "https://www.facebook.com/groups/costureros/posts/123456/", "fecha": "2026-11-18 15:42",
                  "texto": "Se necesita rectista para polos en Gamarra"}]
        e = enlaces_validos(lista)[0]
        self.assertEqual(e["fecha"], "2026-11-18 15:42")
        p = Perfil(tipo="taller", nombre="x", enlaces=[e])
        self.assertIn(p.enlaces_vista[0]["fecha_hora"], ("18 nov, 3:42 p. m.", "18 nov 2026, 3:42 p. m."))

    def test_ficha_muestra_texto_y_enlace_pero_la_red_solo_al_admin(self):
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        p = Perfil.objects.create(tipo="taller", nombre="Taller con texto", origen="importado", zona=zona,
                                  redes="facebook", anuncios=1,
                                  enlaces=[{"url": "https://www.facebook.com/groups/costureros/posts/123456/",
                                            "red": "facebook", "fecha": "2026-11-18 08:31",
                                            "texto": "Se busca remallador para bibirís de licra"}])
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn("Se busca remallador para bibirís de licra", html)
        self.assertIn('datetime="2026-11-18T08:31"', html)
        self.assertIn("8:31 a. m.", html)
        self.assertNotIn("bibirís de licra\" ", html.split("</head>")[0])  # el texto no va al meta de Google
        self.assertIn('href="https://www.facebook.com/groups/costureros/posts/123456/"', html)
        self.assertNotIn("Facebook", html)
        self.assertNotIn("ph-facebook-logo", html)
        admin = Usuario.objects.create_user(celular="955000997", nombre="Admin", is_staff=True)
        self.client.force_login(admin)
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn("En Facebook", html)
        self.assertIn("Solo admin", html)

    def test_boton_publicacion_aunque_el_primero_sea_solo_foto(self):
        p = Perfil(tipo="taller", nombre="x", enlaces=[
            {"url": "", "red": "whatsapp", "fecha": "2026-11-18", "img": "anuncios/a.webp"},
            {"url": "https://www.facebook.com/groups/costureros/posts/1/", "red": "facebook", "fecha": "2026-11-17"}])
        self.assertEqual(p.primer_enlace["url"], "https://www.facebook.com/groups/costureros/posts/1/")


class WhatsAppAnuncioTests(TestCase):
    """Percy 18-11-2026: si el anuncio público traía WhatsApp, se escribe desde la ficha; el número no va en el HTML."""
    def setUp(self):
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        self.p = Perfil.objects.create(tipo="taller", nombre="Taller wa", origen="importado", zona=zona,
                                       whatsapp_anuncio="949282666")

    def test_numero_no_va_en_el_html_y_pide_entrar(self):
        html = self.client.get(self.p.get_absolute_url()).content.decode()
        self.assertNotIn("949282666", html)
        self.assertIn("Entrar y escribir por WhatsApp", html)  # council UX 22-11-2026: sin sesión dice que primero se entra
        url = reverse("directorio:contactar_perfil", args=[self.p.pk])
        self.assertIn(f"/cuenta/entrar/?next={url}", html)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.assertNotIn("wa.me", self.client.get(url)["Location"])

    def test_con_cuenta_abre_whatsapp_y_registra(self):
        u = Usuario.objects.create_user(celular="955000999", nombre="Ana")
        self.client.force_login(u)
        r = self.client.get(reverse("directorio:contactar_perfil", args=[self.p.pk]))
        self.assertTrue(r["Location"].startswith("https://wa.me/51949282666?text="))
        self.assertEqual(self.p.contactos.count(), 1)

    def test_sin_numero_no_hay_boton(self):
        self.p.whatsapp_anuncio = ""
        self.p.save()
        self.assertNotIn("Escribir por WhatsApp", self.client.get(self.p.get_absolute_url()).content.decode())
        u = Usuario.objects.create_user(celular="955000998", nombre="Ana")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("directorio:contactar_perfil", args=[self.p.pk])).status_code, 404)

    def test_foto_del_anuncio_se_copia_en_webp(self):
        import tempfile
        from io import StringIO
        from pathlib import Path
        from django.core.files.storage import default_storage
        from directorio.management.commands.importar_hipertex import enlaces_validos
        with tempfile.TemporaryDirectory() as d:
            Image.new("RGB", (1200, 900), "red").save(Path(d) / "0123456789abcdef.jpg")
            entrada = [{"url": "", "red": "whatsapp", "img": "0123456789abcdef.jpg", "fecha": "2026-11-18"},
                       {"url": "", "img": "../../secreto.jpg"}]
            self.assertEqual(enlaces_validos(entrada, d), [])  # sin OCR no se publica: no se sabe qué muestra
            salida = enlaces_validos(entrada, d, {"0123456789abcdef.jpg": []})
        self.assertEqual(len(salida), 1)
        self.assertEqual(salida[0]["img"], "anuncios/0123456789abcdef.webp")
        self.assertEqual(salida[0]["url"], "")
        with default_storage.open(salida[0]["img"]) as f:
            self.assertLessEqual(max(Image.open(f).size), 640)
        default_storage.delete(salida[0]["img"])


class LimpiarFotoAnuncioTests(_TestCase):
    """Percy 18-11-2026 (opción 1): sin nombre del autor, sin comentarios y con el celular difuminado."""
    def test_recorta_cabecera_y_comentarios_y_difumina_numero(self):
        import tempfile
        from io import StringIO
        from pathlib import Path
        from directorio.fotos_anuncio import limpiar
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "a.png"
            im = Image.new("RGB", (420, 360), "white")
            im.paste((0, 0, 0), (100, 120, 220, 135))  # «987654321» escrito en el afiche
            im.save(ruta)
            cajas = [{"t": "Ana Pérez", "w": [["Ana", 60, 15, 30, 14], ["Pérez", 95, 15, 40, 14]]},
                     {"t": "SE NECESITA COSTURERA", "w": [["SE", 12, 70, 20, 20], ["NECESITA", 40, 70, 90, 20]]},
                     {"t": "987 654 321", "w": [["987", 100, 120, 35, 15], ["654", 140, 120, 35, 15], ["321", 180, 120, 40, 15]]},
                     {"t": "Luis Gómez · 2 h", "w": [["Luis", 66, 230, 30, 12], ["Gómez", 100, 230, 40, 12], ["2", 150, 230, 8, 12], ["h", 160, 230, 8, 12]]},
                     {"t": "Responder", "w": [["Responder", 106, 260, 60, 12]]}]
            res = limpiar(ruta, cajas)
        self.assertEqual(res.size[1], 230 - 6 - 56)  # desde debajo de la cabecera hasta antes del comentario
        self.assertGreater(res.getpixel((160, 127 - 56))[0], 30)  # el número ya no es negro sólido

    def test_casi_todo_comentarios_no_se_publica(self):
        import tempfile
        from io import StringIO
        from pathlib import Path
        from directorio.fotos_anuncio import limpiar
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "b.png"
            Image.new("RGB", (420, 173), "white").save(ruta)
            cajas = [{"t": "Ana", "w": [["Ana", 60, 15, 30, 14]]}, {"t": "Responder", "w": [["Responder", 106, 70, 60, 12]]}]
            self.assertIsNone(limpiar(ruta, cajas))


class FormularioFichaMovilTest(TestCase):
    """Council móvil 18-11-2026: orden de la ficha y obligatorios (un parche los dejó fuera de __init__)."""
    def test_orden_y_obligatorios(self):
        from directorio.forms import PerfilForm
        f = PerfilForm(tipo="taller")
        self.assertEqual(list(f.fields)[:4], ["avatar", "nombre", "zona", "descripcion"])
        self.assertTrue(f.fields["zona"].required)
        self.assertEqual([c.name for c in f.basicos()], ["nombre", "zona", "prendas"])
        self.assertIn("anios_experiencia", [c.name for c in f.extras()])
        self.assertEqual(f.fields["pedido_minimo"].widget.attrs.get("inputmode"), "numeric")
        self.assertTrue(PerfilForm(tipo="tienda").fields["rubros"].required)


class SegmentosImportadosTests(TestCase):
    """Percy 19-11-2026: cliente busca taller; taller/servicio ofrece; maquinista sabe una máquina; venta de máquinas = tienda."""

    def importar(self, filas):
        import json
        import tempfile
        from io import StringIO
        from django.core.management import call_command
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(filas, f)
        call_command("importar_hipertex", archivo=f.name, stdout=StringIO())

    def fila(self, tipo, clave, **extra):
        return {"tipo": tipo, "clave": clave, "tel": "", "zona": "", "prendas": [], "maquinas": [], "servicios": [],
                "busca_personal": False, "anuncios": 1, "ultimo": "", "redes": [], "enlaces": [], **extra}

    def test_pretinado_no_es_tienda_de_avios_y_maquinas_son_tienda(self):
        self.importar([self.fila("proveedor", "tel:900000001", servicios=["Pretina y elástico"]),
                       self.fila("tienda", "tel:900000002", maquinas=["Remalladora"], rubros=["Máquinas de coser"]),
                       self.fila("maquinista", "tel:900000003", maquinas=["remalladora", "recta"], zona="Ate")])
        pre, tienda, maq = Perfil.objects.order_by("id")
        self.assertEqual((pre.tipo, list(pre.rubros.values_list("slug", flat=True))), ("proveedor", []))
        self.assertTrue(pre.servicios.filter(slug="pretinado-y-multiaguja").exists())
        self.assertEqual(tienda.tipo, "tienda")
        self.assertTrue(tienda.rubros.filter(slug="maquinas-de-coser").exists())
        self.assertEqual((maq.tipo, maq.especialidad.slug, maq.activo), ("maquinista", "remalladora", True))
        self.assertEqual(maq.nombre, "Maquinista de recta y remalle en Ate")
        self.assertEqual(tienda.nombre, "Venta de remalladora en Lima")


class MaquinistaFacebookTests(SegmentosImportadosTests):
    """Percy 19-11-2026: maquinista de Facebook sin número → se le escribe por DM con su nombre de Facebook."""
    FB = {"perfil": "https://www.facebook.com/100007641135575", "nombre": "Marco Mercado"}

    def test_exportar_acepta_facebook_sin_celular_y_descarta_anonimos(self):
        import importlib.util
        from pathlib import Path
        from django.conf import settings
        spec = importlib.util.spec_from_file_location("exp", Path(settings.BASE_DIR) / "scripts" / "exportar_hipertex.py")
        exp = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(exp)
        except Exception as e:  # depende de la carpeta de Hipertex en esta PC
            self.skipTest(f"sin Hipertex: {e}")
        a = {"red": "facebook", "autor": "Marco Mercado", "perfil": "https://www.facebook.com/100007641135575/"}
        self.assertEqual(exp._facebook_autor(a), self.FB)
        self.assertEqual(exp._facebook_autor({**a, "autor": "Participante anónimo"}), {})
        self.assertEqual(exp._facebook_autor({**a, "perfil": "https://www.facebook.com/groups/123/posts/4"}), {})
        self.assertEqual(exp._facebook_autor({**a, "red": "tiktok"}), {})

    def test_ficha_muestra_nombre_y_contacto_pasa_por_cuenta(self):
        self.importar([self.fila("maquinista", "fb:100007641135575", maquinas=["remalladora"], zona="Ate", facebook=self.FB, ultimo=self.hoy()),
                       self.fila("taller", "fb:1", zona="Ate", facebook=self.FB)])  # solo maquinistas
        maq, taller = Perfil.objects.order_by("id")
        self.assertEqual((maq.facebook_nombre, taller.facebook_perfil), ("Marco Mercado", ""))
        self.assertTrue(maq.tiene_facebook and maq.activo)
        html = self.client.get(maq.get_absolute_url()).content.decode()
        self.assertIn("Ofrecerle trabajo por Facebook", html)
        self.assertIn('content="noindex', html)
        self.assertIn("Marco Mercado", html)
        self.assertNotIn("100007641135575", html)  # el perfil no va en el HTML
        url = reverse("directorio:contactar_facebook", args=[maq.pk])
        self.assertNotIn("facebook.com", self.client.get(url)["Location"])
        self.client.force_login(Usuario.objects.create_user(celular="955000997", nombre="Ana"))
        self.assertEqual(self.client.get(url)["Location"], self.FB["perfil"])
        self.assertEqual(maq.contactos.count(), 1)
        self.assertEqual(self.client.get(reverse("directorio:contactar_facebook", args=[taller.pk])).status_code, 404)

    def test_con_whatsapp_no_sale_facebook(self):
        self.importar([self.fila("maquinista", "tel:949282666", tel="949282666", maquinas=["recta"], zona="Ate", facebook=self.FB)])
        p = Perfil.objects.get()
        self.assertFalse(p.tiene_facebook)
        self.assertNotIn("por Facebook", self.client.get(p.get_absolute_url()).content.decode())

    def test_anuncio_viejo_no_muestra_facebook(self):
        self.importar([self.fila("maquinista", "fb:1234567", maquinas=["recta"], zona="Ate", facebook=self.FB, ultimo="2026-01-01")])
        self.assertFalse(Perfil.objects.get().tiene_facebook)

    def test_enlace_raro_o_ficha_reclamada_no_redirige(self):
        self.importar([self.fila("maquinista", "fb:100007641135575", maquinas=["remalladora"], zona="Ate", facebook=self.FB, ultimo=self.hoy())])
        p = Perfil.objects.get()
        u = Usuario.objects.create_user(celular="955000996", nombre="Ana")
        self.client.force_login(u)
        url = reverse("directorio:contactar_facebook", args=[p.pk])
        for malo in ("https://otro.com/x", "facebook.com/marco", "https://www.facebook.com/login.php", "https://www.facebook.com/sharer.php"):
            Perfil.objects.filter(pk=p.pk).update(facebook_perfil=malo)
            self.assertEqual(self.client.get(url).status_code, 404, malo)
        Perfil.objects.filter(pk=p.pk).update(facebook_perfil=self.FB["perfil"], dueno=Usuario.objects.create_user(celular="955000995", nombre="Dueño"))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotIn("por Facebook", self.client.get(p.get_absolute_url()).content.decode())

    def test_listado_muestra_chip_sin_enlace(self):
        self.importar([self.fila("maquinista", "fb:100007641135575", maquinas=["remalladora"], zona="Ate", facebook=self.FB, ultimo=self.hoy())])
        html = self.client.get("/maquinistas/").content.decode()
        self.assertIn("Tiene Facebook", html)
        self.assertNotIn("100007641135575", html)
        ficha = self.client.get(Perfil.objects.get().get_absolute_url()).content.decode()
        self.assertNotIn('target="_blank"', ficha.split("btn-fb")[1].split(">")[0])

    def hoy(self):
        from datetime import date
        return date.today().isoformat()


class PrivacidadAnunciosTests(TestCase):
    """Council QA 19-11-2026: ningún celular, nombre ni domicilio de persona en el texto publicado."""

    def test_celulares_nombres_y_relleno(self):
        from directorio.management.commands.importar_hipertex import texto_anuncio
        for t in ("para más información llamar 94728,4841 o WhatsApp", "pedidos al 994/183/843", "cel (994) 183 843",
                  "busco trabajo de costurero 921 483"):
            limpio = texto_anuncio(t)
            self.assertFalse(any(x in limpio for x in ("4841", "843", "921 483")), limpio)
        self.assertNotIn("Brenda", texto_anuncio("Hola mi nombre es Brenda Gutierrez cuento con máquina recta"))
        self.assertNotIn("S/25", texto_anuncio("Vendo recubridora siruba sin uso S/25 LA VICTORIA, LM VENDO MÁQUINA"))
        persona = texto_anuncio("Busco trabajo en recta. Vivo por José Galvez las palmas. Gracias", persona=True)
        self.assertNotIn("Galvez", persona)


class ServicioFichaPersonalAvisoTests(TestCase):
    """Percy 19-11-2026: taller que da servicio = ficha; «se necesita costurero» = aviso aparte."""
    def _json(self, filas):
        import json, tempfile
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(filas, f, ensure_ascii=False); f.close()
        return f.name

    def setUp(self):
        from directorio.management.commands.importar_hipertex import ref_privada
        self.zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        self.p = Perfil.objects.create(tipo="taller", nombre="Taller importado", origen="importado", zona=self.zona,
                                       origen_ref=ref_privada("hipertex:taller:k1"), whatsapp_anuncio="949282666")
        self.p.prendas.add(Prenda.objects.first() or Prenda.objects.create(nombre="Polos", slug="polos"))

    def _importar(self, da_servicio, fecha):
        from django.core.management import call_command
        archivo = self._json([{"tipo": "taller", "clave": "k1", "tel": "949282666", "da_servicio": da_servicio,
                               "personal": [{"url": "https://www.facebook.com/groups/costureros/posts/77/", "fecha": fecha, "img": "",
                                             "texto": "Se necesita remallador para polos WhatsApp 949282666 Juan Perez 3 min Yo", "id": "a1"},
                                            {"url": "", "fecha": "2026-01-01 10:00", "img": "", "texto": "Viejo: se necesita costurera", "id": "a2"}]}])
        call_command("importar_avisos_personal", archivo=archivo, stdout=BytesIO() and __import__("io").StringIO())

    def test_publicacion_de_personal_es_aviso_y_ficha_sale_de_talleres(self):
        from django.utils import timezone
        hoy = timezone.localtime().strftime("%Y-%m-%d %H:%M")
        self._importar(False, hoy)
        self.p.refresh_from_db()
        self.assertFalse(self.p.da_servicio)
        a = Aviso.objects.get(origen="importado")
        self.assertEqual((a.tipo, a.perfil_id, a.autor_id), ("personal", self.p.pk, None))
        self.assertNotIn("949282666", a.detalle + a.titulo)
        self.assertNotIn("Juan", a.detalle)
        self.assertTrue(a.titulo.startswith("Se necesita remallador para polos"))
        self.assertEqual((a.vence - a.creado).days, 14)
        self.assertEqual(Aviso.objects.filter(origen="importado").count(), 1)  # el de enero ya venció: no entra
        self.assertNotContains(self.client.get("/talleres/"), self.p.get_absolute_url())
        self.assertContains(self.client.get("/talleres/?personal=1"), self.p.get_absolute_url())
        html = self.client.get("/avisos/").content.decode()
        self.assertIn("Se necesita remallador para polos", html)
        self.assertNotIn("949282666", html)
        self.assertIn("Ahora busca personal", self.client.get(self.p.get_absolute_url()).content.decode())
        # responder abre el WhatsApp de su anuncio (pasa por /contactar/, con cuenta)
        self.client.force_login(Usuario.objects.create_user(celular="955000996", nombre="Ana"))
        r = self.client.get(reverse("directorio:contactar_aviso", args=[a.pk]))
        self.assertTrue(r["Location"].startswith("https://wa.me/51949282666?text="))

    def test_taller_que_da_servicio_sigue_en_talleres(self):
        from django.utils import timezone
        self._importar(True, timezone.localtime().strftime("%Y-%m-%d %H:%M"))
        self.p.refresh_from_db()
        self.assertTrue(self.p.da_servicio)
        self.assertContains(self.client.get("/talleres/"), self.p.get_absolute_url())

    def test_discriminatorio_queda_para_revision_y_reclamada_sigue_en_talleres(self):
        import io, json, tempfile
        from django.core.management import call_command
        from django.utils import timezone
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump([{"tipo": "taller", "clave": "k1", "tel": "949282666", "da_servicio": False,
                    "personal": [{"url": "", "fecha": timezone.localtime().strftime("%Y-%m-%d %H:%M"), "img": "",
                                  "texto": "Necesito costurera para polos, no chamorros", "id": "x"}]}], f); f.close()
        call_command("importar_avisos_personal", archivo=f.name, stdout=io.StringIO())
        self.assertEqual(Aviso.objects.get(origen="importado").estado, "oculto")
        self.assertNotIn("chamorros", self.client.get("/avisos/").content.decode())
        Perfil.objects.filter(pk=self.p.pk).update(tiene_dueno=True)
        self.assertContains(self.client.get("/talleres/"), self.p.get_absolute_url())


class CatalogoTiendaTests(TestCase):
    """Percy 19-11-2026: en una tienda cada publicación es un producto (nombre, precio, preguntar por WhatsApp)."""
    def test_precio_y_nombre(self):
        from sitio.templatetags.chambatex import precio_venta, producto_venta
        self.assertEqual(precio_venta("motor a 220 voltios precio 1100"), 1100)
        self.assertIsNone(precio_venta("a 50 metros del mercado"))
        self.assertEqual(precio_venta("Se vende a 480 soles"), 480)
        self.assertEqual(producto_venta("VENTA de RECUBRIDORA ZOJE X OCASION con motor HOSHING precio.1100 soles"),
                         "Recubridora zoje x ocasion con motor hoshing")

    def test_preguntar_por_maquina_solo_con_sus_productos(self):
        from urllib.parse import unquote
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        p = Perfil.objects.create(tipo="tienda", nombre="Tienda", origen="importado", zona=zona, whatsapp_anuncio="949282666",
                                  enlaces=[{"url": "", "red": "", "fecha": "2026-11-18", "img": "",
                                            "texto": "Vendo recubridora Siruba precio 1700 soles"}])
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn("En venta", html)
        self.assertIn("S/ 1,700.00", html)
        self.client.force_login(Usuario.objects.create_user(celular="955000995", nombre="Ana"))
        url = reverse("directorio:contactar_perfil", args=[p.pk])
        self.assertIn("anuncio de Recubridora Siruba", unquote(self.client.get(url, {"sobre": "Recubridora Siruba"})["Location"]))
        self.assertNotIn("ChambaTex vende", unquote(self.client.get(url, {"sobre": "ChambaTex vende barato"})["Location"]))


@override_settings(MODO_PRUEBA=True, OTP_MOSTRAR_EN_PANTALLA=True)
class RoboDeCuentaTests(TestCase):
    """Council 22-11-2026: con el código en pantalla nadie puede abrir la cuenta de otro escribiendo su celular."""

    def pedir(self, cliente, cel):
        r = cliente.post(reverse("cuentas:entrar"), {"celular": cel})
        return r, cliente.session.get("ingreso_codigo_dev")

    def entrar(self, cliente, cel):
        _, codigo = self.pedir(cliente, cel)
        return cliente.post(reverse("cuentas:codigo"), {"codigo": codigo, "nombre": "Prueba", "rol": "taller", "acepto": "on"})

    def test_otro_navegador_no_abre_cuenta_existente(self):
        Usuario.objects.create_user("987100100", "Dueña del taller")
        r, codigo = self.pedir(self.client, "987100100")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(codigo)
        self.assertContains(r, "Este número ya tiene cuenta")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_mismo_navegador_vuelve_a_entrar(self):
        self.entrar(self.client, "987100200")
        self.client.post(reverse("cuentas:salir"))
        self.assertNotIn("_auth_user_id", self.client.session)
        r = self.entrar(self.client, "987100200")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), Usuario.objects.get(celular="987100200").pk)
        otro = Client()
        _, codigo = self.pedir(otro, "987100200")
        self.assertIsNone(codigo)

    def test_equipo_nunca_entra_con_codigo_en_pantalla(self):
        admin = Usuario.objects.create_superuser("987100300", password="clave-larga-123")
        self.client.force_login(admin)
        self.client.get("/")  # aunque haya usado este navegador
        self.client.post(reverse("cuentas:salir"))  # Client.logout() borraría también las cookies
        _, codigo = self.pedir(self.client, "987100300")
        self.assertIsNone(codigo)

    def test_cuenta_creada_mientras_esperaba_el_codigo_no_se_abre(self):
        _, codigo = self.pedir(self.client, "987100400")
        Usuario.objects.create_user("987100400", "Llegó primero")
        r = self.client.post(reverse("cuentas:codigo"), {"codigo": codigo, "acepto": "on"})
        self.assertContains(r, "Este número ya tiene cuenta")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_sesion_abierta_de_antes_queda_recordada(self):
        u = Usuario.objects.create_user("987100500", "Ya tenía sesión")
        self.client.force_login(u)
        self.client.get("/")
        self.client.post(reverse("cuentas:salir"))  # Client.logout() borraría también las cookies
        self.assertEqual(self.entrar(self.client, "987100500").status_code, 302)

    def test_ficha_no_promete_cuidar_de_estafas(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller Z", dueno=Usuario.objects.create_user("987100600", "Z"))
        self.assertNotContains(self.client.get(p.get_absolute_url()), "estafas")

    @override_settings(MODO_PRUEBA=False, OTP_MOSTRAR_EN_PANTALLA=False)
    def test_con_sms_real_entra_desde_cualquier_navegador(self):
        Usuario.objects.create_user("987100700", "Con SMS")
        with patch("cuentas.views.sms.enviar") as enviar:
            self.client.post(reverse("cuentas:entrar"), {"celular": "987100700"})
            self.assertTrue(enviar.called)


class Council20261122Tests(TestCase):
    """Hallazgos del council del 22-11-2026."""

    def test_ficha_con_dueno_vacia_no_va_primera(self):
        zona = Zona.objects.get(slug="ate")
        Perfil.objects.create(tipo="taller", nombre="Vacía", dueno=Usuario.objects.create_user("987200100", "V"), zona=zona, da_servicio=True)
        llena = Perfil.objects.create(tipo="taller", nombre="Llena", dueno=Usuario.objects.create_user("987200200", "L"), zona=zona,
                                      descripcion="Hacemos polos y poleras.", da_servicio=True)
        from directorio.busqueda import Busqueda
        from django.http import QueryDict
        self.assertEqual(Busqueda("taller", QueryDict()).resultados().first(), llena)

    def test_pestana_cuenta_lo_mismo_que_el_listado(self):
        Perfil.objects.create(tipo="taller", nombre="Solo pidió gente", origen="importado")  # no da servicio: no sale en Talleres
        Perfil.objects.create(tipo="taller", nombre="Da servicio", origen="importado", da_servicio=True)
        r = self.client.get("/talleres/")
        n = r.context["pagina"].paginator.count
        self.assertIn(("talleres", "Talleres", n), [tuple(x) for x in r.context["pestanas"]])

    def test_og_de_cada_pagina_es_propio(self):
        html = self.client.get(reverse("guia:precios")).content.decode()
        self.assertIn('og:title" content="Precios de confección', html)
        self.assertIn('og:description" content="Cuánto se cobra', html)

    def test_descripcion_sale_del_admin(self):
        conf = Configuracion.actual()
        conf.descripcion = "Descripción editada en el panel."
        conf.save()
        self.assertContains(self.client.get(reverse("terminos")), 'name="description" content="Descripción editada en el panel."')

    def test_anuncio_en_mayusculas_se_lee_en_tipo_oracion(self):
        from sitio.templatetags.chambatex import sin_gritos
        self.assertEqual(sin_gritos("NECESITO COSTURERA PARA TELA PLANA. PAGO SEMANAL EN GAMARRA"),
                         "Necesito costurera para tela plana. Pago semanal en gamarra")
        self.assertEqual(sin_gritos("Necesito costurera en SJL"), "Necesito costurera en SJL")

    def test_datos_ayuda_a_autocompletar(self):
        html = self.client.get(reverse("datos")).content.decode()
        self.assertIn('autocomplete="email"', html)
        self.assertIn('inputmode="tel"', html)
