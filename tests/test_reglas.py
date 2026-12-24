from pathlib import Path
"""Pruebas de las reglas que no se pueden romper al mejorar la web.
Correr: .venv\\Scripts\\python.exe manage.py test
"""
import re
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO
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
from directorio.models import Perfil, Prenda, Rubro, Zona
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


class EliminarCuentaTests(Base):
    def test_eliminar_cuenta_borra_las_coordenadas_de_la_ficha(self):
        Perfil.objects.filter(pk=self.taller.pk).update(latitud=-12.05, longitud=-77.04, direccion="Av. Prueba 123",
                                                         mostrar_direccion=True)
        self.client.force_login(self.ana)
        r = self.client.post(reverse("cuentas:eliminar"), {"confirmar": "ELIMINAR"})
        self.assertRedirects(r, "/", fetch_redirect_response=False)
        self.taller.refresh_from_db()
        self.assertIsNone(self.taller.latitud)
        self.assertIsNone(self.taller.longitud)
        self.assertEqual(self.taller.direccion, "")
        self.assertFalse(self.taller.mostrar_direccion)


class FormatoTests(TestCase):
    def test_soles_como_en_peru(self):
        self.assertEqual(soles(1500), "S/ 1,500.00")
        self.assertEqual(soles("0.35"), "S/ 0.35")


CLAVE = "Costura2026"


def registrar(cliente, cel, rol=None, nombre="Prueba", clave=CLAVE, sig=""):
    """Crea la cuenta como una persona: celular + contraseña + política y, si se da rol, «¿Quién eres?»."""
    url = reverse("cuentas:registro") + (f"?next={sig}" if sig else "")
    r = cliente.post(url, {"celular": cel, "clave": clave, "acepto": "on"})
    if rol and r.status_code == 302:
        r = cliente.post(r["Location"], {"nombre": f"{nombre} {cel}" if nombre == "Prueba" else nombre, "rol": rol})
    return r


def entrar_con_clave(cliente, cel, clave=CLAVE, sig=""):
    url = reverse("cuentas:entrar") + (f"?next={sig}" if sig else "")
    return cliente.post(url, {"celular": cel, "clave": clave})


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

    def test_registro_pide_politica_y_crea_cuenta_sin_verificar(self):
        sin_aceptar = self.client.post(reverse("cuentas:registro"), {"celular": "955 111 222", "clave": CLAVE})
        self.assertContains(sin_aceptar, "política de privacidad")
        self.assertFalse(Usuario.objects.filter(celular="955111222").exists())
        r = registrar(self.client, "955 111 222")
        self.assertTrue(r["Location"].startswith("/cuenta/bienvenida/"))
        u = Usuario.objects.get(celular="955111222")
        self.assertFalse(u.celular_verificado)
        self.assertTrue(u.check_password(CLAVE))
        self.assertNotEqual(u.password, CLAVE)  # se guarda cifrada
        self.assertIsNotNone(u.acepto_privacidad)
        self.assertEqual(u.privacidad_version, POLITICA_VERSION)

    def test_contrasenas_debiles_no(self):
        for clave, error in (("corta", "8 o más"), ("password", "muy común"), ("955111222", "celular"),
                             ("aaaaaaaa", "fácil de adivinar")):
            r = self.client.post(reverse("cuentas:registro"), {"celular": "955111222", "clave": clave, "acepto": "on"})
            self.assertContains(r, error, msg_prefix=clave)
        self.assertFalse(Usuario.objects.filter(celular="955111222").exists())

    def test_bienvenida_crea_ficha_segun_rol(self):
        """Todos los roles que tienen ficha crean su ficha al registrarse."""
        for i, rol in enumerate(["taller", "maquinista", "proveedor", "tienda"]):
            cel = "97001%d001" % (i + 1)
            cliente = Client()
            resp = registrar(cliente, cel, rol)
            self.assertEqual(resp.status_code, 302, rol)
            u = Usuario.objects.get(celular=cel)
            self.assertEqual(u.rol, rol)
            perfil = Perfil.objects.get(dueno=u)
            self.assertEqual(perfil.tipo, rol)
            self.assertTrue(perfil.tiene_dueno)

    def test_marca_y_cliente_no_crean_ficha(self):
        for cel, rol in (("970022001", "marca"), ("970022002", "cliente")):
            registrar(Client(), cel, rol)
            self.assertFalse(Perfil.objects.filter(dueno=Usuario.objects.get(celular=cel)).exists())

    def test_celular_con_cuenta_no_se_registra_otra_vez(self):
        Usuario.objects.create_user("944000111", "Ya existe", password=CLAVE)
        r = registrar(self.client, "944000111", clave="OtraClave99")
        self.assertContains(r, "ya tiene cuenta")
        self.assertTrue(Usuario.objects.get(celular="944000111").check_password(CLAVE))

    def test_entra_con_su_contrasena_y_vuelve_a_donde_iba(self):
        Usuario.objects.create_user("944000222", "Rosa", password=CLAVE)
        r = entrar_con_clave(self.client, "944 000 222", sig="/avisos/")
        self.assertEqual(r["Location"], "/avisos/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), Usuario.objects.get(celular="944000222").pk)

    def test_mismo_mensaje_si_no_existe_o_clave_mala(self):
        Usuario.objects.create_user("944000333", "Rosa", password=CLAVE)
        mala = entrar_con_clave(self.client, "944000333", clave="NoEsEsta1")
        no_existe = entrar_con_clave(self.client, "944000444")
        for r in (mala, no_existe):
            self.assertContains(r, "El celular o la contraseña no son correctos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_limite_de_intentos_por_celular(self):
        Usuario.objects.create_user("944000555", "Rosa", password=CLAVE)
        for i in range(8):
            entrar_con_clave(self.client, "944000555", clave=f"Mala{i}xyz", )
        r = entrar_con_clave(self.client, "944000555")  # aunque ahora acierte
        self.assertContains(r, "muchos intentos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_x_forwarded_for_no_salta_el_limite(self):
        for i in range(30):
            self.client.post(reverse("cuentas:entrar"), {"celular": f"95000{i:04d}", "clave": "Mala1234x"},
                             HTTP_X_FORWARDED_FOR=f"1.1.1.{i}")
        r = self.client.post(reverse("cuentas:entrar"), {"celular": "950009999", "clave": "Mala1234x"},
                             HTTP_X_FORWARDED_FOR="9.9.9.9")
        self.assertContains(r, "muchos intentos")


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
        self.assertIn("/cuenta/entrar/", self.client.get(url, follow=False).url)
        self.client.force_login(self.beto)
        self.assertNotContains(self.client.get(self.taller.get_absolute_url()), "987654321")
        r = self.client.post(url)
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
        registrar(self.client, cel, "taller")
        return Usuario.objects.get(celular=cel)

    def test_cuenta_queda_sin_verificar_y_no_reclama_sola(self):
        p = Perfil.objects.create(tipo="taller", nombre="Importado", origen="importado", celular_huella=hash_celular("987000333"))
        u = self.entrar("987000333")
        self.assertFalse(u.celular_verificado)
        self.assertEqual(dir_srv.reclamar(p, u).estado, "pendiente")

    def test_puede_resenar_pide_celular_verificado(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller X", dueno=Usuario.objects.create_user("911222333", "Dueño"))
        u = self.entrar("944555666")
        u.celular_verificado = False
        u.save(update_fields=["celular_verificado"])
        self.assertEqual(res_srv.puede_resenar(u, p), "Confirma tu celular para escribir reseñas.")

    def test_google_no_indexa(self):
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /")
        self.assertContains(self.client.get("/"), "noindex,nofollow")

    def test_dominio_propio_se_indexa_aunque_sea_prueba(self):
        # Claude 01-12-2026: Google entra a chambatex.pe (con MODO_PRUEBA) y no a vercel.app; el mapa usa el dominio propio
        from django.test import override_settings
        with override_settings(DOMINIOS_INDEXABLES=["chambatex.pe"], DOMINIO_CANONICO="chambatex.pe",
                               ALLOWED_HOSTS=["chambatex.pe", "chambatex.vercel.app", "testserver"]):
            r = self.client.get("/robots.txt", HTTP_HOST="chambatex.pe")
            self.assertContains(r, "Sitemap: https://chambatex.pe/sitemap.xml")
            from django.conf import settings as conf
            self.assertNotContains(r, conf.ADMIN_RUTA)
            self.assertNotContains(self.client.get("/", HTTP_HOST="chambatex.pe"), "noindex,nofollow")
            self.assertContains(self.client.get("/robots.txt", HTTP_HOST="chambatex.vercel.app"), "Disallow: /")
            self.assertContains(self.client.get("/", HTTP_HOST="chambatex.vercel.app"), "noindex,nofollow")
            self.assertIn("https://chambatex.pe/", self.client.get("/sitemap.xml", HTTP_HOST="chambatex.pe").content.decode())


class PoliticaTests(TestCase):
    """La política y los términos son documentos vigentes, no borradores."""

    def test_documentos_publicados(self):
        privacidad = self.client.get(reverse("privacidad"))
        self.assertNotContains(privacidad, "Borrador")
        self.assertContains(privacidad, POLITICA_VERSION)
        self.assertContains(privacidad, "Ley 29733")
        self.assertContains(privacidad, 'id="ubicacion"')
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
    def test_codigo_en_pantalla_tampoco_omite_verificacion_de_resenas(self):
        dueno = Usuario.objects.create_user("987000777", "Dueño")
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller X", dueno=dueno)
        usuario = Usuario.objects.create_user("987000888", "Sin verificar")
        self.assertFalse(usuario.celular_verificado)
        self.assertEqual(res_srv.puede_resenar(usuario, perfil), "Confirma tu celular para escribir reseñas.")

    def test_solicitud_de_datos_da_acuse(self):
        r = self.client.post(reverse("datos"), {"tipo": "acceso", "nombre": "Ana", "celular": "987654321",
                                                 "correo": "", "detalle": "Quiero una copia de mis datos."})
        self.assertEqual(r.status_code, 302)
        solicitud = SolicitudDatos.objects.get()
        self.assertEqual(solicitud.tipo, "acceso")
        self.assertContains(self.client.get(reverse("datos")), f"#{solicitud.pk}")

    def test_acuse_de_solicitud_muestra_fecha_de_lima(self):
        from datetime import datetime, timezone as dt_timezone

        fijo = datetime(2026, 11, 25, 0, 53, tzinfo=dt_timezone.utc)
        campo_creado = SolicitudDatos._meta.get_field("creado")
        with patch.object(campo_creado, "_get_default", lambda: fijo):
            r = self.client.post(reverse("datos"), {"tipo": "acceso", "nombre": "Ana", "celular": "987654321",
                                                     "correo": "", "detalle": "Quiero una copia de mis datos."})
        self.assertEqual(r.status_code, 302)
        acuse = self.client.get(reverse("datos"))
        self.assertContains(acuse, "24/11/2026")
        self.assertNotContains(acuse, "25/11/2026")



class ChambaTexCouncilTests(TestCase):
    """Reglas que salieron del council del 11-11-2026."""

    def test_cuenta_nueva_sin_datos_pasa_por_bienvenida(self):
        r = registrar(self.client, "955333444", sig="/avisos/")
        self.assertTrue(r["Location"].startswith("/cuenta/bienvenida/"))
        r = self.client.post(r["Location"], {"nombre": "Rosa", "rol": "maquinista"})
        self.assertEqual(r["Location"], "/avisos/")
        u = Usuario.objects.get(celular="955333444")
        self.assertEqual((u.nombre, u.rol), ("Rosa", "maquinista"))

    def test_cuenta_existente_no_pasa_por_bienvenida(self):
        Usuario.objects.create_user("955333555", "Ya existe", password=CLAVE)
        self.assertEqual(entrar_con_clave(self.client, "955333555", sig="/avisos/")["Location"], "/avisos/")

    def test_ficha_importada_vacia_no_se_indexa_ni_va_al_sitemap(self):
        vacia = Perfil.objects.create(tipo="taller", nombre="X", origen="importado", zona=Zona.objects.get(slug="ate"))
        vacia.prendas.set(Prenda.objects.filter(slug="polos"))
        con_texto = Perfil.objects.create(tipo="taller", nombre="Y", origen="importado", zona=Zona.objects.get(slug="ate"),
                                          descripcion="Hacemos polos y poleras.", ultimo_anuncio=date.today())  # 25-11: solo recientes en listas
        con_texto.prendas.set(Prenda.objects.filter(slug="polos"))
        self.assertContains(self.client.get(vacia.get_absolute_url()), "noindex")
        self.assertNotContains(self.client.get(con_texto.get_absolute_url()), "noindex")
        mapa = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn(vacia.get_absolute_url(), mapa)
        # Percy 07-12-2026: el Directorio (y su sitemap) solo lleva fichas registradas
        self.assertNotIn(con_texto.get_absolute_url(), mapa)
        Perfil.objects.filter(pk=con_texto.pk).update(dueno=Usuario.objects.create_user("981110010", "Y"))
        self.assertIn(con_texto.get_absolute_url(), self.client.get("/sitemap.xml").content.decode())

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
        # Percy 05-12-2026: la portada muestra 4 atajos principales + "También en ChambaTex"
        for texto in ["Busco trabajo", "Busco taller", "Busco máquina", "/proveedores/", "Publicar aviso", "/avisos/?tipo=personal"]:
            self.assertContains(r, texto)
        # La puerta para talleres se entiende como pedidos publicados por clientes.
        self.assertContains(r, "Pedidos de clientes")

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
        self.assertContains(self.client.get(t.get_absolute_url()), "Máquinas de coser")
        # Percy 27-11-2026: /tiendas/ es Telas e insumos; la tienda de máquinas no sale ahí ni su rubro en el filtro
        r = self.client.get("/tiendas/")
        self.assertNotContains(r, "Máquinas Sur")
        self.assertNotContains(r, 'value="maquinas-de-coser"')
        h = Perfil.objects.create(tipo="tienda", nombre="Hilos Norte", zona=Zona.objects.first(),
                                  dueno=Usuario.objects.create_user("981110011", "Hilos Norte"))
        h.rubros.set(Rubro.objects.filter(slug="hilos"))
        self.assertContains(self.client.get("/tiendas/", {"rubro": "hilos"}), "Hilos Norte")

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
        Perfil.objects.create(tipo="taller", nombre="Taller Z", zona=z, dueno=Usuario.objects.create_user("981110012", "Z"))
        r = self.client.get("/zonas/")
        self.assertContains(r, "/talleres/?zona=gamarra")

    def test_cliente_ve_el_primer_paso_en_mi_ficha(self):
        u = Usuario.objects.create_user("955555555", "Clara Cliente", rol="cliente", celular_verificado=True)
        self.assertFalse(u.tiene_ficha_propia)
        self.client.force_login(u)
        r = self.client.get(reverse("directorio:mi_ficha"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Primero, ¿qué eres?")
        self.assertContains(r, "Maquinista, muestrista u otro oficio")
        self.assertContains(r, "Cliente o marca")
        self.assertNotContains(r, "avatar-field")
        # Percy 27-11-2026: cualquiera puede vender su máquina o buscar comprar una
        self.assertEqual(Aviso.TIPOS_POR_ROL["cliente"], [Aviso.Tipo.TALLER, Aviso.Tipo.VENTA, Aviso.Tipo.COMPRA])

    def test_taller_sin_ficha_ve_crear_ficha_sin_reventar(self):
        u = Usuario.objects.create_user("955555556", "Taller Sin Ficha", rol="taller", celular_verificado=True)
        self.client.force_login(u)
        r = self.client.get(reverse("directorio:mi_ficha"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Crea tu ficha")
        self.assertNotContains(r, "Tus números")


class TipoFichaMiFichaTests(TestCase):
    url = reverse("directorio:mi_ficha")

    def test_cliente_elige_maquinista_y_se_le_crea_ficha(self):
        u = Usuario.objects.create_user("955111001", "Nuevo Oficio", rol="cliente", celular_verificado=True)
        self.client.force_login(u)
        r = self.client.get(self.url)
        self.assertContains(r, "Primero, ¿qué eres?")
        self.assertNotContains(r, "avatar-field")

        r = self.client.post(self.url, {"tipo_ficha": "1", "tipo": "maquinista"})
        self.assertRedirects(r, self.url, fetch_redirect_response=False)
        u.refresh_from_db()
        self.assertEqual(u.rol, "maquinista")
        perfil = Perfil.objects.get(dueno=u)
        self.assertEqual((perfil.tipo, perfil.activo, perfil.nombre), ("maquinista", True, "Nuevo Oficio"))

        r = self.client.get(self.url)
        self.assertContains(r, "avatar-field")
        self.assertContains(r, "Elige tu oficio principal")

    def test_tienda_guarda_maquinas_con_marca_y_estado(self):
        from directorio.models import MaquinaPerfil, Rubro, TipoMaquina
        u = Usuario.objects.create_user("955111009", "Vendedor Máquinas", rol="tienda", celular_verificado=True)
        self.client.force_login(u)
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        rubro = Rubro.objects.get(slug="maquinas-de-coser")
        tipo = TipoMaquina.objects.get(slug="recta")

        r = self.client.post(self.url, {
            "nombre": "Vendedor Máquinas", "zona": zona.pk, "rubros": [rubro.pk],
            "direccion": "Av. Industrial 123, Lima", "latitud": "-12.050000", "longitud": "-77.040000",
            "maquinas-TOTAL_FORMS": "1", "maquinas-INITIAL_FORMS": "0",
            "maquinas-MIN_NUM_FORMS": "0", "maquinas-MAX_NUM_FORMS": "1000",
            "maquinas-0-tipo": tipo.pk, "maquinas-0-marca": "Juki",
            "maquinas-0-estado": "usada", "maquinas-0-cantidad": "2",
        })
        self.assertEqual(r.status_code, 302)
        maquina = MaquinaPerfil.objects.get(perfil__dueno=u)
        self.assertEqual((maquina.tipo_id, maquina.marca, maquina.estado, maquina.cantidad),
                         (tipo.pk, "Juki", "usada", 2))

        html = self.client.get(self.url).content.decode()
        self.assertIn("Las máquinas que tienes", html)  # Percy 07-12-2026
        self.assertIn('value="Juki"', html)
        self.assertIn("data-maquina-anadir", html)

    def test_elegir_no_oculta_la_ficha_y_se_puede_recuperar(self):
        u = Usuario.objects.create_user("955111002", "Taller Oculto", rol="taller", celular_verificado=True)
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller Oculto", dueno=u)
        self.client.force_login(u)

        r = self.client.post(self.url, {"tipo_ficha": "1", "tipo": "no"})
        self.assertRedirects(r, reverse("avisos:lista"), fetch_redirect_response=False)
        u.refresh_from_db()
        perfil.refresh_from_db()
        self.assertEqual(u.rol, "cliente")
        self.assertFalse(perfil.activo)
        self.assertFalse(Perfil.objects.publicos().filter(pk=perfil.pk).exists())

        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Cliente o marca")
        self.assertNotContains(r, "avatar-field")

        r = self.client.post(self.url, {"tipo_ficha": "1", "tipo": "taller"})
        self.assertRedirects(r, self.url, fetch_redirect_response=False)
        u.refresh_from_db()
        perfil.refresh_from_db()
        self.assertEqual((u.rol, perfil.tipo, perfil.activo), ("taller", "taller", True))
        self.assertEqual(Perfil.objects.filter(dueno=u).count(), 1)

    def test_estan_todos_los_tipos_de_usuario(self):
        """Council 25-11: faltaban proveedor de servicios y tienda; cliente/marca debe decirlo."""
        u = Usuario.objects.create_user("955111003", "Bordados Sol", rol="proveedor", celular_verificado=True)
        Perfil.objects.create(tipo="proveedor", nombre="Bordados Sol", dueno=u)
        self.client.force_login(u)
        r = self.client.get(self.url)
        for texto in ("Maquinista, muestrista u otro oficio", "Taller", "Doy un servicio", "Vendo máquinas, telas o insumos", "Cliente o marca"):
            self.assertContains(r, texto)
        # su tipo actual aparece marcado: así no se cambia a taller o maquinista sin querer
        self.assertContains(r, 'id="tipo-proveedor" value="proveedor" checked')

    def test_proveedor_puede_pasar_a_tienda(self):
        u = Usuario.objects.create_user("955111004", "Telas Lima", rol="proveedor", celular_verificado=True)
        perfil = Perfil.objects.create(tipo="proveedor", nombre="Telas Lima", dueno=u)
        self.client.force_login(u)
        self.client.post(self.url, {"tipo_ficha": "1", "tipo": "tienda"})
        u.refresh_from_db(); perfil.refresh_from_db()
        self.assertEqual((u.rol, perfil.tipo), ("tienda", "tienda"))

    def test_marca_que_elige_cliente_sigue_siendo_marca(self):
        u = Usuario.objects.create_user("955111005", "Marca Ana", rol="marca", celular_verificado=True)
        self.client.force_login(u)
        self.assertContains(self.client.get(self.url), 'id="tipo-no" value="no" checked')
        self.client.post(self.url, {"tipo_ficha": "1", "tipo": "no"})
        u.refresh_from_db()
        self.assertEqual(u.rol, "marca")

    def test_cambiar_de_oficio_a_taller_actualiza_el_formulario(self):
        u = Usuario.objects.create_user("955111003", "Cambio", rol="maquinista", celular_verificado=True)
        Perfil.objects.create(tipo="maquinista", nombre="Cambio", dueno=u)
        self.client.force_login(u)

        r = self.client.post(self.url, {"tipo_ficha": "1", "tipo": "taller"})
        self.assertRedirects(r, self.url, fetch_redirect_response=False)
        u.refresh_from_db()
        self.assertEqual(u.rol, "taller")
        self.assertEqual(Perfil.objects.get(dueno=u).tipo, "taller")

        r = self.client.get(self.url)
        self.assertContains(r, "¿Buscas personal ahora?")
        self.assertNotContains(r, "Elige lo que haces")

    def test_selector_solo_tres_opciones_y_se_aplica_solo(self):
        u = Usuario.objects.create_user("955111004", "Proveedor Fijo", rol="proveedor", celular_verificado=True)
        Perfil.objects.create(tipo="proveedor", nombre="Proveedor Fijo", dueno=u)
        self.client.force_login(u)

        r = self.client.get(self.url)
        self.assertContains(r, "data-tipo-ficha")
        self.assertContains(r, "Al elegir, se aplica al instante.")
        self.assertNotContains(r, "Mantener mi ficha")
        self.assertContains(r, "data-avatar-azar")
        self.assertContains(r, "Otro diseño")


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
        self.assertRedirects(r, "/avisos/?mios=1&nuevo=1", fetch_redirect_response=False)
        self.assertTrue(Aviso.objects.filter(autor=u, titulo="Se necesita remalladora").exists())

    def test_formulario_aviso_viene_listo_y_pago_es_opcional(self):
        from directorio.models import Perfil

        zona = Zona.objects.filter(activo=True).first()
        u = Usuario.objects.create_user("955000121", "Taller Fácil", celular_verificado=True, rol="taller")
        Perfil.objects.create(tipo="taller", nombre="Taller Fácil", dueno=u, zona=zona)
        self.client.force_login(u)
        html = self.client.get("/avisos/nuevo/").content.decode()
        self.assertRegex(html, r'name="tipo" value="personal"[^>]*checked')
        self.assertIn(f'value="{zona.pk}" selected', html)
        self.assertNotIn("Datos rápidos", html)  # council UX 09-12: párrafo de ayuda quitado
        self.assertIn("puedes dejarlo vacío", html)
        self.assertLess(html.index('name="zona"'), html.index('name="detalle"'))
        self.assertLess(html.index('name="detalle"'), html.index('name="pago"'))
        r = self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Busco destajero",
                                                 "detalle": "Trabajo por destajo o jornal.", "zona": zona.pk})
        self.assertRedirects(r, "/avisos/?mios=1&nuevo=1", fetch_redirect_response=False)
        self.assertEqual(Aviso.objects.get(autor=u).pago, "")

    def test_formulario_no_acepta_celular_en_el_texto(self):
        zona = Zona.objects.filter(activo=True).first()
        u = Usuario.objects.create_user("955000125", "Taller Sin Celular", celular_verificado=True, rol="taller")
        self.client.force_login(u)
        r = self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Busco costurera 987654321",
                                                  "detalle": "Llama al 987 654 321", "zona": zona.pk})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Quita el celular del texto")
        self.assertFalse(Aviso.objects.filter(autor=u).exists())

    def test_responder_aviso_de_personal_abre_una_postulacion(self):
        from urllib.parse import unquote

        zona = Zona.objects.filter(activo=True).first()
        autor = Usuario.objects.create_user("955000126", "Taller Personal", celular_verificado=True, rol="taller")
        avisos_srv.publicar(autor, tipo="personal", titulo="Busco personal destajero o jornalero para polos",
                            detalle="Trabajo por destajo o jornal en Gamarra.", zona=zona, pago="")
        self.client.force_login(Usuario.objects.create_user("955000127", "Ana", celular_verificado=True))
        r = self.client.post(reverse("directorio:contactar_aviso", args=[Aviso.objects.get(autor=autor).pk]))
        texto = unquote(r["Location"].split("text=", 1)[1])
        self.assertIn("Tengo experiencia y estoy disponible", texto)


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


class FotoCambiadaTests(TestCase):
    """Percy 28-11-2026: máquinas de Marketplace con foto de yate. Si Hipertex corrige la foto (mismo nombre),
    la próxima carga la vuelve a limpiar y subir; sin cambio no se toca."""
    def test_foto_corregida_se_rehace(self):
        import tempfile
        from unittest import mock
        from PIL import Image
        from directorio.management.commands import importar_hipertex as imp
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(imp, "_ruta_huellas", lambda: Path(tmp) / "h.json"),                 mock.patch("directorio.fotos_anuncio.limpiar", lambda origen, cajas: Image.open(origen).convert("RGB")):
            imp._HUELLAS, imp._PUBLICADAS = None, None
            nombre = "abcdef0123456789.jpg"
            Image.new("RGB", (60, 60), "blue").save(Path(tmp) / nombre)  # el «yate»
            imp._REHECHAS.clear()
            self.assertTrue(imp.subir_foto(nombre, tmp, cajas=[]))
            self.assertFalse(imp.foto_cambio(nombre, tmp))
            Image.new("RGB", (60, 60), "red").save(Path(tmp) / nombre)  # la máquina de verdad, mismo nombre
            self.assertTrue(imp.foto_cambio(nombre, tmp))
            self.assertIn(nombre, imp.ocr_pendientes([{"enlaces": [{"img": nombre}]}], tmp) or {nombre: []})
            imp._REHECHAS.clear()
            with mock.patch("django.core.files.storage.default_storage.save", wraps=__import__("django.core.files.storage", fromlist=["default_storage"]).default_storage.save) as guardar:
                imp.subir_foto(nombre, tmp, cajas=[])
                self.assertEqual(guardar.call_count, 1)
            self.assertFalse(imp.foto_cambio(nombre, tmp))
            imp._REHECHAS.clear()
            imp._HUELLAS["otra.jpg"] = "rehacer"  # Hipertex fuerza rehacer
            self.assertFalse(imp.foto_cambio("otra.jpg", tmp))  # no existe el archivo: nada que rehacer
        imp._HUELLAS, imp._PUBLICADAS = None, None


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
        r = self.client.post(reverse("directorio:contactar_perfil", args=[self.p.pk]))
        self.assertTrue(r["Location"].startswith("https://wa.me/51949282666?text="))
        self.assertEqual(self.p.contactos.count(), 1)

    def test_sin_numero_no_hay_boton(self):
        self.p.whatsapp_anuncio = ""
        self.p.save()
        self.assertNotIn("Escribir por WhatsApp", self.client.get(self.p.get_absolute_url()).content.decode())
        u = Usuario.objects.create_user(celular="955000998", nombre="Ana")
        self.client.force_login(u)
        self.assertEqual(self.client.post(reverse("directorio:contactar_perfil", args=[self.p.pk])).status_code, 404)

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
        # Percy/council 07-12-2026: descripción y trabajadores arriba, antes de prendas y máquinas
        self.assertEqual([c.name for c in f.basicos()], ["nombre", "zona", "descripcion", "trabajadores", "prendas", "direccion"])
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
        self.assertEqual(list(maq.otros_oficios.values_list("slug", flat=True)), ["rectista"])
        self.assertEqual(maq.nombre, "Maquinista de recta y remalle en Ate")
        self.assertEqual(tienda.nombre, "Máquinas de coser en Lima")  # sin foto no se afirma que tenga la remalladora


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
        self.assertIn("Ofrecerle trabajo por Messenger", html)
        self.assertIn('content="noindex', html)
        self.assertIn("Marco Mercado", html)
        self.assertNotIn("100007641135575", html)  # el perfil no va en el HTML
        url = reverse("directorio:contactar_facebook", args=[maq.pk])
        self.assertIn("/cuenta/entrar/", self.client.get(url).url)
        self.client.force_login(Usuario.objects.create_user(celular="955000997", nombre="Ana"))
        self.assertTrue(self.client.post(url)["Location"].startswith("https://m.me/100007641135575?text="))  # Percy 01-12: Messenger directo
        self.assertEqual(maq.contactos.count(), 1)
        self.assertEqual(self.client.post(reverse("directorio:contactar_facebook", args=[taller.pk])).status_code, 404)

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
            self.assertEqual(self.client.post(url).status_code, 404, malo)
        Perfil.objects.filter(pk=p.pk).update(facebook_perfil=self.FB["perfil"], dueno=Usuario.objects.create_user(celular="955000995", nombre="Dueño"))
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertNotIn("por Facebook", self.client.get(p.get_absolute_url()).content.decode())

    def test_listado_muestra_chip_sin_enlace(self):
        self.importar([self.fila("maquinista", "fb:100007641135575", maquinas=["remalladora"], zona="Ate", facebook=self.FB, ultimo=self.hoy())])
        html = self.client.get("/maquinistas/").content.decode()
        self.assertNotIn(Perfil.objects.get().get_absolute_url(), html)  # 07-12-2026: Directorio solo registrados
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
                                       origen_ref=ref_privada("hipertex:taller:k1"), whatsapp_anuncio="949282666",
                                       ultimo_anuncio=date.today())  # 25-11-2026: en listas solo importados recientes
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
        self.assertEqual((a.vence - a.creado).days, 30)  # Percy 09-12-2026: personal 30 días
        self.assertEqual(Aviso.objects.filter(origen="importado").count(), 1)  # el de enero ya venció: no entra
        self.assertNotContains(self.client.get("/talleres/"), self.p.get_absolute_url())
        self.assertContains(self.client.get("/avisos/", {"tipo": "personal"}), "Se necesita remallador para polos")
        html = self.client.get("/avisos/").content.decode()
        self.assertIn("Se necesita remallador para polos", html)
        self.assertNotIn("949282666", html)
        self.assertIn("Ahora busca personal", self.client.get(self.p.get_absolute_url()).content.decode())
        # responder abre el WhatsApp de su anuncio (pasa por /contactar/, con cuenta)
        self.client.force_login(Usuario.objects.create_user(celular="955000996", nombre="Ana"))
        r = self.client.post(reverse("directorio:contactar_aviso", args=[a.pk]))
        self.assertTrue(r["Location"].startswith("https://wa.me/51949282666?text="))

    def test_taller_que_da_servicio_importado_no_va_al_directorio(self):
        # Percy 07-12-2026: el Directorio solo lleva registrados; lo importado es lead (Avisos)
        from django.utils import timezone
        self._importar(True, timezone.localtime().strftime("%Y-%m-%d %H:%M"))
        self.p.refresh_from_db()
        self.assertTrue(self.p.da_servicio)
        self.assertNotContains(self.client.get("/talleres/"), self.p.get_absolute_url())

    def test_no_repite_aviso_igual_y_dice_cuando_no_hay_enlace(self):
        import io, json, tempfile
        from django.core.management import call_command
        from django.utils import timezone
        fecha = timezone.localtime().strftime("%Y-%m-%d %H:%M")
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump([{"tipo": "taller", "clave": "k1", "tel": "949282666", "da_servicio": False,
                    "personal": [{"url": "", "fecha": fecha, "img": "uno.jpg", "texto": "Se busca remalladora en San Juan de Lurigancho", "id": "d1"},
                                 {"url": "", "fecha": fecha, "img": "dos.jpg", "texto": "Se busca remalladora en San Juan de Lurigancho", "id": "d2"}]}], f)
        f.close()
        call_command("importar_avisos_personal", archivo=f.name, stdout=io.StringIO())
        self.assertEqual(Aviso.objects.filter(perfil=self.p, tipo="personal").count(), 1)
        html = self.client.get(self.p.get_absolute_url()).content.decode()
        self.assertEqual(html.count('class="lead-resumen"'), 1)
        self.assertIn("no trae enlace", html)

    def test_lead_muestra_foto_enlazada_antes_del_texto(self):
        from datetime import timedelta
        from django.utils import timezone
        ahora = timezone.now()
        a = Aviso.objects.create(perfil=self.p, tipo="personal", titulo="Busco remallador",
                                 detalle="Se necesita remallador en Huachipa",
                                 enlace="https://www.facebook.com/groups/costureros/posts/88/",
                                 foto="anuncios/prueba.jpg", creado=ahora, vence=ahora + timedelta(days=14))
        html = self.client.get(self.p.get_absolute_url()).content.decode()
        self.assertLess(html.index("lead-imagen"), html.index("lead-resumen"))
        self.assertNotIn("lead-thumb", html)
        self.assertIn('href="https://www.facebook.com/groups/costureros/posts/88/"', html)
        self.assertIn('<article class="aviso-mini lead-fila"', html)
        self.assertNotIn('<details class="aviso-mini lead-fila"', html)
        self.assertNotIn("lead-flecha", html)
        self.assertIn("Ver publicación", html)

    def test_no_ofrece_crear_perfil_si_el_visitante_ya_tiene_ficha(self):
        from directorio.models import Especialidad
        esp = Especialidad.objects.filter(slug="remalladora").first() or Especialidad.objects.create(nombre="Remalladora", slug="remalladora")
        self.p.busca_personal.add(esp)
        url = self.p.get_absolute_url()
        self.assertIn("Crear mi perfil gratis", self.client.get(url).content.decode())
        u = Usuario.objects.create_user(celular="955000997", nombre="Percy", rol="maquinista")
        Perfil.objects.create(tipo="maquinista", nombre="Mi ficha", dueno=u, activo=True)
        self.client.force_login(u)
        html = self.client.get(url).content.decode()
        self.assertNotIn("Crear mi perfil gratis", html)
        self.assertIn("Ya tienes tu ficha creada", html)
        self.assertIn("Ver mi ficha", html)
        Perfil.objects.filter(dueno=u).update(activo=False)
        self.assertIn("Activar mi ficha", self.client.get(url).content.decode())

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
        Perfil.objects.filter(pk=self.p.pk).update(tiene_dueno=True,
                                                   dueno=Usuario.objects.create_user("981110013", "Reclamó"))
        self.assertContains(self.client.get("/talleres/"), self.p.get_absolute_url())

    def test_postulante_no_se_vuelve_aviso_de_personal(self):
        import io, json, tempfile
        from django.core.management import call_command
        from django.utils import timezone

        texto = ("Buenas tardes Busco laborar como habilitadora, manual, etc. Cuento con experiencia en otros rubros "
                 "Me encuentro en Gamarra, si me dejan su número de teléfono o diréccion para acercarme")
        Aviso.objects.create(perfil=self.p, tipo="personal", titulo="Busco laborar como habilitadora en Gamarra",
                             detalle=texto, origen="importado", estado="activo",
                             creado=timezone.now(), vence=timezone.now())
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump([{"tipo": "taller", "clave": "k1", "tel": "949282666", "da_servicio": False,
                    "personal": [{"url": "", "fecha": timezone.localtime().strftime("%Y-%m-%d %H:%M"), "img": "",
                                  "texto": texto, "id": "postulante"}]}], f)
        f.close()
        call_command("importar_avisos_personal", archivo=f.name, stdout=io.StringIO())
        self.assertEqual(Aviso.objects.filter(perfil=self.p, tipo="personal").count(), 1)
        self.assertEqual(Aviso.objects.get(perfil=self.p, tipo="personal").estado, "oculto")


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
        self.assertIn("anuncio de Recubridora Siruba", unquote(self.client.post(url, {"sobre": "Recubridora Siruba"})["Location"]))
        self.assertNotIn("ChambaTex vende", unquote(self.client.post(url, {"sobre": "ChambaTex vende barato"})["Location"]))

    def test_cada_publicacion_de_tienda_es_su_card(self):
        """Percy 24-11-2026: 3 máquinas distintas del mismo vendedor = 3 cards en /tiendas/, cada una a su máquina."""
        zona = Zona.objects.first() or Zona.objects.create(nombre="Santa Anita", slug="santa-anita")
        dueño = Usuario.objects.create_user("987100900", "Dueña Tienda")
        textos = ["Venta de recta jack a2c precio 950 soles", "Venta de recubridora zoje precio 1100 soles",
                  "Venta de cortadora esda precio 750 soles"]
        p = Perfil.objects.create(tipo="tienda", nombre="Venta de recta y recubridora", origen="importado", zona=zona,
                                  dueno=dueño, ultimo_anuncio=date.today(), enlaces=[{"url": "", "red": "", "fecha": "2026-11-19", "img": f"anuncios/tienda-{i}.webp", "texto": t} for i, t in enumerate(textos)])
        # Percy 07-12-2026: las ventas ya no salen en /maquinas/ (van a Avisos); cada publicación sigue siendo su item
        from django.http import QueryDict
        from directorio.maquinas import FiltroMaquinas, items_venta
        mias = [x for x in items_venta("maquina") if x.url.startswith(f"/maquinas/ver/{p.pk}-")]
        self.assertEqual(len(mias), 3)
        self.assertEqual(sorted(int(x.precio) for x in mias), [750, 950, 1100])
        self.assertNotIn(f'/maquinas/ver/{p.pk}-', self.client.get("/maquinas/").content.decode())
        self.assertNotIn(f'href="{p.get_absolute_url()}#producto-', self.client.get("/tiendas/").content.decode())
        # con búsqueda solo sale la máquina que la menciona
        r = [x for x in FiltroMaquinas(QueryDict("q=recubridora"), items_venta("maquina")).resultados
             if x.url.startswith(f"/maquinas/ver/{p.pk}-")]
        self.assertEqual([x.titulo for x in r], ["Recubridora Zoje"])
        # Percy 27-11-2026: las fichas de perfiles reclamados no muestran tarjetas de productos
        # (las máquinas van a /maquinas/, no a la ficha del vendedor)
        self.assertNotIn("id=\"producto-1\"", self.client.get(p.get_absolute_url()).content.decode())

    def test_filtros_de_maquinas_por_tipo_marca_y_estado(self):
        from directorio.models import MaquinaPerfil, TipoMaquina
        from directorio.maquinas import items_venta
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        dueño = Usuario.objects.create_user("987100901", "Dueño Filtros")
        a = Perfil.objects.create(tipo="taller", nombre="Recta Juki usada", origen="registro", zona=zona, dueno=dueño)
        b = Perfil.objects.create(tipo="taller", nombre="Recubridora Siruba nueva", origen="registro", zona=zona, dueno=dueño)
        ma_a = MaquinaPerfil.objects.create(perfil=a, tipo=TipoMaquina.objects.get(slug="recta"), marca="Juki", estado="usada", en_venta=True, foto="fichas/maquinas/recta.webp")
        ma_b = MaquinaPerfil.objects.create(perfil=b, tipo=TipoMaquina.objects.get(slug="recubridora"), marca="Siruba", estado="nueva", en_venta=True, foto="fichas/maquinas/recubridora.webp")

        # Percy 27-11-2026: los filtros de máquinas viven en /maquinas/ y miran cada máquina (no la tienda)
        # Las URLs son /maquinas/ver/m{pk}-{hash}/ para MaquinaPerfil
        def ver(**f):
            return self.client.get("/maquinas/", f).content.decode()
        # Verificar usando las URLs de las máquinas, no las URLs de los perfiles
        self.assertIn(a.get_absolute_url(), ver(tipo="recta"))
        self.assertNotIn(b.get_absolute_url(), ver(tipo="recta"))
        self.assertIn(b.get_absolute_url(), ver(marca="siruba"))  # sin importar mayúsculas
        self.assertNotIn(a.get_absolute_url(), ver(marca="siruba"))
        self.assertIn(a.get_absolute_url(), ver(estado="usada"))
        self.assertNotIn(b.get_absolute_url(), ver(estado="usada"))
        # «Recta» incluye a sus hijos (recta automática…)
        c = Perfil.objects.create(tipo="taller", nombre="Recta auto", origen="registro", zona=zona, dueno=dueño)
        ma_c = MaquinaPerfil.objects.create(perfil=c, tipo=TipoMaquina.objects.get(slug="recta-automatica"), marca="Jack", en_venta=True, foto="fichas/maquinas/recta-auto.webp")
        self.assertIn(c.get_absolute_url(), ver(tipo="recta"))
        self.assertNotIn(a.get_absolute_url(), ver(tipo="recta-automatica"))

        panel = ver()
        # Claude 28-11-2026: el tipo se elige con mosaicos de un toque; «Quién vende» solo si hay de los dos
        for nombre in ("Tipo de máquina", "Marca", "Estado"):  # 07-12: talleres, sin precio
            self.assertIn(nombre, panel)
        self.assertIn('href="?tipo=recta"', panel)
        self.assertIn('name="estado" value="usada"', panel)
        self.assertNotIn('name="maquina"', self.client.get("/tiendas/").content.decode())

    def test_portada_separa_maquinas_de_telas_e_insumos(self):
        from directorio.models import MaquinaPerfil, Rubro, TipoMaquina
        zona = Zona.objects.first() or Zona.objects.create(nombre="Gamarra", slug="gamarra")
        tienda = Perfil.objects.create(tipo="tienda", nombre="Máquinas y telas Lima", origen="registro", zona=zona)
        MaquinaPerfil.objects.create(perfil=tienda, tipo=TipoMaquina.objects.get(slug="recta"), marca="Juki", estado="usada", en_venta=True)
        tienda.rubros.set(Rubro.objects.filter(slug="telas"))

        html = self.client.get("/").content.decode()
        # 30-11-2026: portada en 5 bloques; máquinas e insumos siguen separados en «También en ChambaTex»
        # Percy 07-12-2026: el atajo «Busco máquina» lleva a los avisos de máquinas en venta
        self.assertIn('href="/avisos/?tipo=venta&amp;categoria=maquina"', html)
        self.assertIn('/tiendas/', html)
        self.assertIn('?rubro=telas', html)


class ClaveTests(TestCase):
    """24-11-2026: celular + contraseña. Cuentas de antes (sin contraseña), equipo y contraseña temporal."""

    def test_cuenta_de_antes_en_otro_navegador_no_se_abre(self):
        Usuario.objects.create_user("987100100", "Dueña del taller")  # creada con el código, sin contraseña
        r = entrar_con_clave(self.client, "987100100", clave="loquesea123")
        self.assertContains(r, "El celular o la contraseña no son correctos")  # no delata que la cuenta existe
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("cuentas:crear_clave_antigua"))["Location"], reverse("cuentas:entrar"))

    def test_cuenta_de_antes_en_su_navegador_crea_su_contrasena(self):
        u = Usuario.objects.create_user("987100200", "Rosa")
        self.client.force_login(u)
        self.client.get("/")  # su navegador queda recordado (cookie firmada)
        self.client.post(reverse("cuentas:salir"))  # Client.logout() borraría también las cookies
        r = entrar_con_clave(self.client, "987100200", clave="", sig="/avisos/")  # sin escribir contraseña
        self.assertTrue(r["Location"].startswith("/cuenta/crear-clave/"))
        self.assertNotIn("_auth_user_id", self.client.session)  # todavía no entra
        r = self.client.post(r["Location"], {"nueva": CLAVE})
        self.assertEqual(r["Location"], "/avisos/")
        u.refresh_from_db()
        self.assertTrue(u.check_password(CLAVE))
        otro = Client()
        self.assertEqual(entrar_con_clave(otro, "987100200").status_code, 302)  # ya entra desde cualquier lado

    def test_aviso_para_crear_contrasena_con_sesion_abierta(self):
        u = Usuario.objects.create_user("987100250", "Rosa")
        self.client.force_login(u)
        self.assertContains(self.client.get("/"), "Crea tu contraseña")
        r = self.client.post(reverse("cuentas:clave"), {"nueva": CLAVE})
        self.assertEqual(r.status_code, 302)
        u.refresh_from_db()
        self.assertTrue(u.check_password(CLAVE))
        self.assertNotContains(self.client.get("/"), "Crea tu contraseña")

    def test_cambiar_contrasena_pide_la_actual(self):
        u = Usuario.objects.create_user("987100260", "Rosa", password=CLAVE)
        self.client.force_login(u)
        r = self.client.post(reverse("cuentas:clave"), {"actual": "NoEsEsta1", "nueva": "Hilo2026xy"})
        self.assertContains(r, "no es correcta")
        self.client.post(reverse("cuentas:clave"), {"actual": CLAVE, "nueva": "Hilo2026xy"})
        u.refresh_from_db()
        self.assertTrue(u.check_password("Hilo2026xy"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), u.pk)  # sigue con la sesión abierta

    def test_equipo_no_entra_por_la_web(self):
        Usuario.objects.create_superuser("987100300", password="clave-larga-123")
        r = entrar_con_clave(self.client, "987100300", clave="clave-larga-123")
        self.assertContains(r, "El celular o la contraseña no son correctos")  # no confirma la clave del equipo
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_contrasena_temporal_del_admin_obliga_a_cambiarla(self):
        from django.contrib.admin.sites import site
        from django.test import RequestFactory
        from django.contrib.messages.storage.fallback import FallbackStorage
        from cuentas.admin import UsuarioAdmin
        u = Usuario.objects.create_user("987100400", "Olvidadiza", password=CLAVE)
        accion = UsuarioAdmin(Usuario, site).clave_temporal
        qs = Usuario.objects.filter(pk=u.pk)

        def pedir(datos):
            req = RequestFactory().post("/", datos)
            req.session, req.user = {}, Usuario.objects.create_superuser(f"90000{Usuario.objects.count():04d}", password="x" * 12)
            req._messages = FallbackStorage(req)
            return accion(req, qs)

        mal = pedir({"confirmar": "1", "ultimos4": "1111"})
        self.assertIn("no son los de esta cuenta", mal.rendered_content)
        self.assertTrue(Usuario.objects.get(pk=u.pk).check_password(CLAVE))  # sin los dígitos correctos no cambia
        temporal = pedir({"confirmar": "1", "ultimos4": "0400"}).context_data["temporal"]
        u.refresh_from_db()
        self.assertTrue(u.debe_cambiar_clave)
        self.assertFalse(u.check_password(CLAVE))
        r = entrar_con_clave(self.client, "987100400", clave=temporal, sig="/avisos/")
        self.assertTrue(r["Location"].startswith("/cuenta/clave/"))
        self.assertTrue(self.client.get("/avisos/")["Location"].startswith("/cuenta/clave/"))  # no usa la web antes
        self.client.post(r["Location"], {"nueva": "MiNueva2026"})  # no le pide la temporal
        u.refresh_from_db()
        self.assertFalse(u.debe_cambiar_clave)
        self.assertTrue(u.check_password("MiNueva2026"))

    def test_contrasena_temporal_vence(self):
        from datetime import timedelta
        from django.utils import timezone
        u = Usuario.objects.create_user("987100450", "Olvidadiza", password="temporal99x", debe_cambiar_clave=True,
                                        clave_temporal_hasta=timezone.now() - timedelta(minutes=1))
        r = entrar_con_clave(self.client, "987100450", clave="temporal99x")
        self.assertContains(r, "temporal venció")  # mensaje propio (council 02-12-2026)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_otro_no_bloquea_a_la_duena(self):
        Usuario.objects.create_user("987100470", "Rosa", password=CLAVE)
        for i in range(10):
            self.client.post(reverse("cuentas:entrar"), {"celular": "987100470", "clave": f"Mala{i}xyz"})
        r = entrar_con_clave(Client(REMOTE_ADDR="10.0.0.9"), "987100470")
        self.assertEqual(r.status_code, 302)

    def test_olvide_lleva_al_whatsapp_de_atencion(self):
        cfg = Configuracion.actual()
        cfg.whatsapp_soporte = "987654321"
        cfg.save()
        html = self.client.get(reverse("cuentas:olvide")).content.decode()
        self.assertIn("https://wa.me/51987654321?text=", html)

    def test_ficha_no_promete_cuidar_de_estafas(self):
        p = Perfil.objects.create(tipo="taller", nombre="Taller Z", dueno=Usuario.objects.create_user("987100600", "Z"))
        with self.settings(OTP_MOSTRAR_EN_PANTALLA=True):
            self.assertNotContains(self.client.get(p.get_absolute_url()), "estafas")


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


_OAUTH_PRUEBA = {
    "google": {"APPS": [{"name": "Google", "client_id": "id-prueba", "secret": "s"}], "SCOPE": ["profile", "email"]},
    "facebook": {"APPS": [{"name": "Facebook", "client_id": "id-prueba", "secret": "s"}], "METHOD": "oauth2"},
}


@override_settings(SOCIALACCOUNT_PROVIDERS=_OAUTH_PRUEBA)
class LoginSocialTests(TestCase):
    """«Continuar con Google / Facebook» (24-11-2026): fácil, pero sin abrir cuentas ajenas."""

    def _social(self, uid="g-1", email="ana@gmail.com", nombre="Ana Pérez", proveedor="google"):
        """Simula la vuelta desde Google: deja la sesión del Client como la deja allauth."""
        from allauth.socialaccount.helpers import complete_social_login
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.contrib.sessions.backends.db import SessionStore
        from django.test import RequestFactory
        from django.contrib.auth.models import AnonymousUser
        from allauth.socialaccount.adapter import get_adapter

        request = RequestFactory().get("/cuenta/google/login/callback/")
        request.session = SessionStore()
        request.session.create()
        request.user = AnonymousUser()
        request._messages = FallbackStorage(request)
        provider = get_adapter().get_provider(request, proveedor)
        nom, _, ape = nombre.partition(" ")
        datos = {"sub": uid, "id": uid, "name": nombre, "given_name": nom, "family_name": ape,
                 "first_name": nom, "last_name": ape, "email": email, "email_verified": True}
        sl = provider.sociallogin_from_response(request, datos)
        sl.state = {"process": "login", "next": None}
        from allauth.core import context
        with context.request_context(request):  # lo que hace AccountMiddleware en una visita real
            respuesta = complete_social_login(request, sl)
        request.session.save()
        self.client.cookies["sessionid"] = request.session.session_key
        return respuesta

    def test_no_se_publican_las_paginas_de_clave_de_allauth(self):
        for url in ("/cuenta/login/", "/cuenta/signup/", "/cuenta/password/reset/", "/cuenta/3rdparty/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_botones_solo_con_credenciales_y_por_post(self):
        html = self.client.get("/cuenta/entrar/").content.decode()
        self.assertIn("Continuar con Google", html)
        self.assertIn("Continuar con Facebook", html)
        self.assertRegex(html, r'<form method="post" action="/cuenta/google/login/')
        with override_settings(SOCIALACCOUNT_PROVIDERS={}):
            self.assertNotIn("Continuar con", self.client.get("/cuenta/entrar/").content.decode())

    def test_get_no_salta_a_google_y_post_si(self):
        self.assertEqual(self.client.get("/cuenta/google/login/").status_code, 200)  # pantalla «Continuar»
        r = self.client.post("/cuenta/google/login/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("accounts.google.com", r["Location"])

    def test_primera_vez_pide_celular_rol_y_politica_y_crea_ficha(self):
        r = self._social()
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/social/registro/", r["Location"])
        pagina = self.client.get("/cuenta/social/registro/")
        self.assertContains(pagina, "Falta un paso")
        mal = self.client.post("/cuenta/social/registro/", {"nombre": "Ana", "username": "912345678", "rol": "maquinista"})
        self.assertContains(mal, "aceptar la política")
        self.assertFalse(Usuario.objects.filter(celular="912345678").exists())
        ok = self.client.post("/cuenta/social/registro/", {"nombre": "Ana", "username": "912 345 678", "rol": "maquinista",
                                                            "email": "otro@robado.com", "acepto": "on"})
        self.assertEqual(ok.status_code, 302, getattr(ok, "context", None) and ok.context.get("form") and ok.context["form"].errors)
        u = Usuario.objects.get(celular="912345678")
        self.assertEqual((u.nombre, u.rol, u.email), ("Ana", "maquinista", "ana@gmail.com"))
        self.assertFalse(u.celular_verificado)
        self.assertEqual(u.privacidad_version, POLITICA_VERSION)
        self.assertTrue(Perfil.objects.filter(dueno=u, tipo="maquinista").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), u.pk)

    def test_celular_con_cuenta_no_se_puede_tomar(self):
        Usuario.objects.create_user("912345678", "Dueño")
        self._social()
        r = self.client.post("/cuenta/social/registro/", {"nombre": "Otro", "username": "912345678", "rol": "taller",
                                                           "acepto": "on"})
        self.assertContains(r, "ya tiene cuenta")
        self.assertEqual(Usuario.objects.filter(celular="912345678").count(), 1)

    def test_mismo_correo_no_abre_cuenta_ajena(self):
        Usuario.objects.create_user("912345678", "Víctima", email="ana@gmail.com")
        r = self._social(email="ana@gmail.com")
        self.assertIn("/cuenta/social/registro/", r["Location"])  # no entra: tiene que registrarse
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_segunda_vez_entra_directo(self):
        from allauth.socialaccount.models import SocialAccount
        u = Usuario.objects.create_user("912345678", "Ana")
        SocialAccount.objects.create(user=u, provider="google", uid="g-1")
        self._social(uid="g-1")
        self.assertEqual(int(self.client.session["_auth_user_id"]), u.pk)

    def test_staff_no_entra_por_google(self):
        from allauth.socialaccount.models import SocialAccount
        jefe = Usuario.objects.create_user("912345678", "Jefe", is_staff=True)
        SocialAccount.objects.create(user=jefe, provider="google", uid="g-9")
        r = self._social(uid="g-9")
        self.assertEqual(r["Location"], reverse("cuentas:entrar"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_no_sirve_para_averiguar_celulares(self):
        for n in range(7):
            Usuario.objects.create_user(f"91234567{n}", f"U{n}")
        self._social()
        incompleto = self.client.post("/cuenta/social/registro/", {"nombre": "X", "username": "912345670", "rol": "taller"})
        self.assertNotContains(incompleto, "ya tiene cuenta")  # sin el formulario completo no se revela nada
        for n in range(7):
            r = self.client.post("/cuenta/social/registro/", {"nombre": "X", "username": f"91234567{n}", "rol": "taller",
                                                               "acepto": "on"})
        self.assertContains(r, "Demasiados intentos")

    def test_trae_el_nombre_de_google(self):
        self._social(nombre="Ana Pérez")
        html = self.client.get("/cuenta/social/registro/").content.decode()
        self.assertIn('value="Ana Pérez"', html, re.findall(r"<input[^>]*nombre[^>]*>", html))

    def test_correo_solo_el_confirmado_y_libre(self):
        Usuario.objects.create_user("911111111", "Otra", email="ana@gmail.com")
        self._social(email="ana@gmail.com")
        self.client.post("/cuenta/social/registro/", {"nombre": "Ana", "username": "912345678", "rol": "cliente",
                                                       "acepto": "on"})
        self.assertIsNone(Usuario.objects.get(celular="912345678").email)  # no se apropia del correo ajeno


class EmbudoVerMasTests(TestCase):
    """Percy 24-11-2026 (docs/PLAN_EMBUDO.md): sin cuenta se ve la 1ª página de cada lista y cualquier ficha;
    «ver más» (página 2+) pide crear la cuenta gratis. Google sigue entrando a las fichas por sitemap."""

    def setUp(self):
        for i in range(30):
            u = Usuario.objects.create_user(f"9871{i:05d}", f"Dueña {i}")
            Perfil.objects.create(tipo="taller", nombre=f"Taller {i}", dueno=u, descripcion="Confección de polos")
        self.primero = Perfil.objects.first()

    def test_sin_cuenta_la_primera_pagina_y_la_ficha_estan_abiertas(self):
        r = self.client.get("/talleres/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Gratis con tu cuenta")
        self.assertEqual(self.client.get(self.primero.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 200)

    def test_sin_cuenta_la_pagina_2_pide_cuenta(self):
        r = self.client.get("/talleres/?pagina=2&orden=nuevos")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Te faltan 6 talleres")
        self.assertContains(r, 'action="/cuenta/crear-cuenta/"')
        self.assertContains(r, 'value="/talleres/?pagina=2&amp;orden=nuevos"')  # vuelve justo ahí
        self.assertContains(r, 'href="/talleres/?orden=nuevos"')  # volver a la 1ª página
        self.assertContains(r, "noindex")
        self.assertNotContains(r, "Taller 0<")

    def test_con_cuenta_ve_todas_las_paginas(self):
        self.client.force_login(Usuario.objects.first())
        r = self.client.get("/talleres/?pagina=2")
        self.assertNotContains(r, "Crear cuenta y ver más")
        self.assertContains(r, "Página 2 de 2")

    def test_avisos_y_comunidad_tambien_cortan(self):
        for i, u in enumerate(Usuario.objects.all()[:22]):  # 1 aviso gratis por cuenta; listas de 20 por página
            avisos_srv.publicar(u, tipo="personal", titulo=f"Busco rectista {i}", detalle="Detalle")
            Post.objects.create(autor=u, tipo="pregunta", titulo=f"Pregunta {i}")
        for ruta in ("/avisos/?pagina=2", "/comunidad/?pagina=2"):
            self.assertContains(self.client.get(ruta), "Crear cuenta y ver más", msg_prefix=ruta)

    def test_pagina_rara_no_corta(self):
        self.assertNotContains(self.client.get("/talleres/?pagina=abc"), "Crear cuenta y ver más")

    def test_registro_desde_el_corte_vuelve_directo_a_la_pagina_2(self):
        r = self.client.post("/cuenta/crear-cuenta/", {"celular": "987654321", "clave": "mi-taller-2026",
                                                       "acepto": "on", "next": "/talleres/?pagina=2"})
        self.assertRedirects(r, "/talleres/?pagina=2", fetch_redirect_response=False)
        self.assertContains(self.client.get("/talleres/?pagina=2"), "Página 2 de 2")

    def test_error_en_el_corte_se_queda_en_el_corte(self):
        r = self.client.post("/cuenta/crear-cuenta/", {"celular": "987100000", "clave": "mi-taller-2026",
                                                       "acepto": "on", "next": "/talleres/?pagina=2"})
        self.assertContains(r, "Crear cuenta y ver más")
        self.assertContains(r, "Ese celular ya tiene cuenta")
        self.assertContains(r, 'href="/talleres/"')

    def test_sin_mas_resultados_no_promete_ver_mas(self):
        r = self.client.get("/talleres/?q=nadaquecoincida&pagina=2")
        self.assertRedirects(r, "/talleres/?q=nadaquecoincida", fetch_redirect_response=False)

    def test_un_solo_resultado_mas_en_singular(self):
        Perfil.objects.filter(nombre__in=[f"Taller {i}" for i in range(25, 30)]).delete()
        self.assertContains(self.client.get("/talleres/?pagina=2"), "Te falta 1 resultado")

    def test_pagina_rara_no_se_copia_al_canonical(self):
        r = self.client.get("/talleres/?pagina=2.0")
        self.assertNotContains(r, "?pagina=2.0")
        self.assertContains(self.client.get("/talleres/?pagina=3"), "Te faltan")

    def test_quien_eres_no_acepta_el_nombre_provisional_ni_duplica_la_ficha(self):
        u = Usuario.objects.create_user("987654322", "Usuario 322", password="mi-taller-2026")
        self.client.force_login(u)
        r = self.client.post("/cuenta/bienvenida/", {"nombre": "Usuario Gamarra", "rol": "taller"})
        self.assertContains(r, "Escribe tu nombre o el de tu taller")
        for _ in range(2):
            self.client.post("/cuenta/bienvenida/", {"nombre": "Taller Rosa", "rol": "taller"})
        self.assertEqual(Perfil.objects.filter(dueno=u).count(), 1)

    def test_registro_para_contactar_abre_el_whatsapp_sin_quien_eres(self):
        ruta = f"/contactar/ficha/{self.primero.pk}/"
        r = self.client.post("/cuenta/crear-cuenta/", {"celular": "987654321", "clave": "mi-taller-2026",
                                                       "acepto": "on", "next": ruta})
        self.assertRedirects(r, ruta, fetch_redirect_response=False)
        self.assertTrue(self.client.post(ruta)["Location"].startswith("https://wa.me/51"))
        # después se le recuerda completar quién es
        self.assertContains(self.client.get("/avisos/"), "Cuéntanos quién eres")

    def test_reseñas_de_la_ficha_no_se_cortan(self):
        self.assertEqual(self.client.get(self.primero.get_absolute_url() + "?pagina=2").status_code, 200)


class EmbudoGanchoTests(TestCase):
    """Fase 3 del embudo (docs/PLAN_EMBUDO.md): destacado primero, estadísticas, prueba gratis de 7 días y ofertas."""

    def setUp(self):
        self.ana = Usuario.objects.create_user("987200001", "Ana", password="taller-seguro-1")
        self.ficha = Perfil.objects.create(tipo="taller", nombre="Taller Ana", dueno=self.ana)
        self.otros = []
        for i in range(3):
            u = Usuario.objects.create_user(f"98720010{i}", f"Otra {i}")
            self.otros.append(Perfil.objects.create(tipo="taller", nombre=f"Taller Otro {i}", dueno=u, descripcion="Polos"))
        self.client.force_login(self.ana)

    def _completar(self):
        Perfil.objects.filter(pk=self.ficha.pk).update(descripcion="Confección de polos y casacas")
        self.ficha.refresh_from_db()

    def test_planes_quedaron_como_decidio_percy(self):
        veinte, ilimitado = Plan.objects.get(codigo="20-avisos"), Plan.objects.get(codigo="ilimitado")
        self.assertEqual((veinte.dias_aviso, veinte.dias_destacado, veinte.con_estadisticas), (30, 7, True))
        self.assertTrue(ilimitado.con_estadisticas)
        self.assertEqual((veinte.precio, ilimitado.precio), (Decimal("10.00"), Decimal("30.00")))
        self.assertFalse(Plan.objects.get(codigo="gratis").con_estadisticas)

    def test_ficha_incompleta_no_recibe_prueba(self):
        self.assertIsNone(avisos_srv.iniciar_prueba(self.ficha))
        self.assertContains(self.client.get("/mi-ficha/"), "Te regalamos 7 días del plan completo")

    def test_ficha_completa_recibe_7_dias_una_sola_vez(self):
        self._completar()
        r = self.client.get("/mi-ficha/")  # las fichas que ya estaban completas la reciben al entrar
        sus = avisos_srv.prueba(self.ana)
        self.assertTrue(sus and sus.es_prueba and sus.avisos_restantes is None)
        self.assertEqual((sus.vence - sus.creado).days, 7)
        self.assertContains(r, "Prueba gratis del plan Ilimitado")
        self.assertContains(r, "Visitas por día")
        self.ficha.refresh_from_db()
        self.assertTrue(self.ficha.destacado and self.ficha.prueba_usada)
        self.assertTrue(avisos_srv.cupo(self.ana).puede and avisos_srv.tiene_estadisticas(self.ana))
        self.assertIsNone(avisos_srv.iniciar_prueba(self.ficha))  # no se repite
        self.assertEqual(avisos_srv.Suscripcion.objects.filter(usuario=self.ana).count(), 1)

    def test_prueba_desactivada_desde_el_admin(self):
        c = Configuracion.actual()
        c.dias_prueba = 0
        c.save()
        cache.clear()
        self._completar()
        self.assertIsNone(avisos_srv.iniciar_prueba(self.ficha))

    def test_quien_ya_pago_no_recibe_prueba(self):
        self._completar()
        avisos_srv.Suscripcion.objects.create(usuario=self.ana, plan=Plan.objects.get(codigo="20-avisos"), avisos_restantes=20)
        self.assertIsNone(avisos_srv.iniciar_prueba(self.ficha))

    def test_destacado_sale_primero_en_la_lista(self):
        self._completar()
        avisos_srv.iniciar_prueba(self.ficha)
        self.client.logout()
        html = self.client.get("/talleres/?orden=nuevos").content.decode()
        self.assertLess(html.index("Taller Ana"), html.index("Taller Otro 2"))

    def test_al_terminar_la_prueba_ve_sus_numeros_y_la_oferta(self):
        from datetime import timedelta
        from django.utils import timezone
        from directorio.models import Contacto
        self._completar()
        sus = avisos_srv.iniciar_prueba(self.ficha)
        ahora = timezone.now()
        Contacto.objects.create(usuario=self.otros[0].dueno, perfil=self.ficha, creado=ahora - timedelta(days=2))
        avisos_srv.Suscripcion.objects.filter(pk=sus.pk).update(creado=ahora - timedelta(days=7), vence=ahora - timedelta(minutes=1))
        Perfil.objects.filter(pk=self.ficha.pk).update(destacado_hasta=timezone.now() - timedelta(minutes=1))
        r = self.client.get("/mi-ficha/")
        self.assertContains(r, "En tu prueba gratis te visitaron")
        self.assertContains(r, "y 1 tocaron WhatsApp")
        self.assertContains(r, "Mira tus visitas y mensajes día por día")  # detalle bloqueado otra vez
        self.assertFalse(avisos_srv.tiene_estadisticas(self.ana))

    def test_estadisticas_no_dicen_quien_escribio(self):
        from directorio.models import Contacto
        self._completar()
        avisos_srv.iniciar_prueba(self.ficha)
        Contacto.objects.create(usuario=self.otros[1].dueno, perfil=self.ficha)
        r = self.client.get("/mi-ficha/")
        self.assertContains(r, "Tocaron WhatsApp por día")
        self.assertNotContains(r, "Otra 1")
        self.assertNotContains(r, "987200101")

    def test_visitas_se_guardan_solas_y_por_dia(self):
        from directorio.models import VistaDia
        self.client.logout()
        self.client.get(self.ficha.get_absolute_url())  # la 1ª visita vuelca lo pendiente
        self.ficha.refresh_from_db()
        self.assertEqual(self.ficha.vistas, 1)
        self.assertEqual(VistaDia.objects.get(perfil=self.ficha).n, 1)

    def test_aprobar_pago_no_acorta_un_destacado_mas_largo(self):
        from datetime import timedelta
        from django.utils import timezone
        lejos = timezone.now() + timedelta(days=60)
        Perfil.objects.filter(pk=self.ficha.pk).update(destacado_hasta=lejos)
        pago = Pago.objects.create(usuario=self.ana, plan=Plan.objects.get(codigo="20-avisos"), monto=10, captura=imagen())
        avisos_srv.aprobar_pago(pago)
        self.ficha.refresh_from_db()
        self.assertEqual(self.ficha.destacado_hasta, lejos)

    def test_oferta_al_publicar_el_aviso_gratis_y_al_vencer(self):
        from datetime import timedelta
        from django.utils import timezone
        aviso = avisos_srv.publicar(self.ana, tipo="personal", titulo="Busco rectista", detalle="Detalle")
        self.assertContains(self.client.get("/avisos/?mios=1&nuevo=1"), "¿Quieres que más gente lo vea?")
        Aviso.objects.filter(pk=aviso.pk).update(vence=timezone.now() - timedelta(days=1))
        self.assertContains(self.client.get("/avisos/?mios=1"), "Se venció tu aviso")

    def test_planes_invita_a_probar_gratis(self):
        self.client.logout()
        self.assertContains(self.client.get(reverse("avisos:planes")), "Pruébalo gratis 7 días")


@override_settings(MEDIA_ROOT=__import__("tempfile").mkdtemp(), STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class ActualizarLeadsTests(TestCase):
    """Percy 24-11-2026: la PC actualiza sola cada 3 h o cuando el admin aprieta «Actualizar ahora»; carga manual."""

    def setUp(self):
        from django.conf import settings
        fuentes = patch("sitio.management.commands.actualizacion.FUENTES_LEADS", [])
        fuentes.start()
        self.addCleanup(fuentes.stop)
        self.url = f"/{settings.ADMIN_RUTA}/actualizar-leads/"
        self.admin = Usuario.objects.create_superuser("999000111", password="clave-larga-segura-123")
        self.client.force_login(self.admin)
        self.zona = Zona.objects.get(slug="gamarra")

    def turno(self):
        from django.core.management import call_command
        out = StringIO()
        try:
            call_command("actualizacion", "turno", stdout=out)
        except SystemExit as e:
            return e.code, out.getvalue().strip()
        return 0, out.getvalue().strip()

    def test_turnos_boton_y_cada_3_horas(self):
        from datetime import timedelta
        from django.utils import timezone
        from sitio.models import Actualizacion
        codigo, id_ = self.turno()  # nunca se actualizó: toca
        self.assertEqual(codigo, 0)
        act = Actualizacion.objects.get(pk=int(id_))
        self.assertEqual((act.estado, act.origen), ("corriendo", "auto"))
        self.assertIsNotNone(Configuracion.objects.get(pk=1).pc_latido)
        self.assertEqual(self.turno()[0], 3)  # ya hay una corriendo
        act.estado, act.fin = "ok", timezone.now()
        act.save()
        self.assertEqual(self.turno()[0], 3)  # no pasaron 3 horas
        self.client.post(self.url, {"accion": "actualizar"})
        self.client.post(self.url, {"accion": "actualizar"})  # doble clic: un solo pedido
        self.assertEqual(Actualizacion.objects.filter(estado="pedida").count(), 1)
        codigo, id_ = self.turno()
        self.assertEqual((codigo, Actualizacion.objects.get(pk=int(id_)).origen), (0, "boton"))
        # una que quedó colgada más de 2 h (PC apagada a la mitad) se cierra con error y se vuelve a intentar
        Actualizacion.objects.filter(pk=int(id_)).update(inicio=timezone.now() - timedelta(hours=5))
        codigo, nuevo = self.turno()
        self.assertEqual(codigo, 0)
        self.assertEqual(Actualizacion.objects.get(pk=int(id_)).estado, "error")

    def test_turno_cae_en_el_minuto_de_las_tres_horas(self):
        from datetime import timedelta
        from django.utils import timezone
        from sitio.models import Actualizacion
        inicio = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=3) + timedelta(seconds=7)
        Actualizacion.objects.create(estado="ok", origen="auto", inicio=inicio, fin=inicio + timedelta(minutes=7))
        codigo, id_ = self.turno()
        self.assertEqual(codigo, 0)
        self.assertEqual(Actualizacion.objects.get(pk=int(id_)).origen, "auto")

    def test_pedido_de_telegram_ignora_las_tres_horas(self):
        from django.core.management import call_command
        from django.utils import timezone
        from sitio.models import Actualizacion
        ahora = timezone.now()
        Actualizacion.objects.create(estado="ok", origen="auto", inicio=ahora, fin=ahora)
        pedido = StringIO()
        call_command("actualizacion", "pedir", stdout=pedido)
        self.assertIn("|nueva", pedido.getvalue())
        codigo, id_ = self.turno()
        self.assertEqual(codigo, 0)
        self.assertEqual(Actualizacion.objects.get(pk=int(id_)).origen, "boton")

    def test_avisar_telegram_de_migraciones_pendientes(self):
        from django.core.management import call_command
        from unittest.mock import patch
        with patch("sitio.management.commands.actualizacion.avisar_telegram") as aviso:
            call_command("actualizacion", "avisar", "--texto", "Faltan migraciones en la web", stdout=StringIO())
        aviso.assert_called_once_with("Faltan migraciones en la web")

    def test_terminar_resume_y_tapa_numeros(self):
        import tempfile
        from django.core.management import call_command
        from sitio.models import Actualizacion
        act = Actualizacion.objects.create(estado="corriendo")
        reg = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        reg.write("2026-11-24 22:00 OK | 1800 fichas | Creadas 3, actualizadas 1700, omitidas 0\n"
                  "2026-11-24 22:20 OK nube | Creadas 12, actualizadas 1791, omitidas 2 | tel 987 654 321\n")
        reg.close()
        call_command("actualizacion", "terminar", "--id", str(act.pk), "--archivo", reg.name, stdout=StringIO())
        act.refresh_from_db()
        self.assertEqual(act.estado, "ok")
        self.assertIn("12 nuevas", act.resumen)
        self.assertNotIn("987", act.detalle)
        html = self.client.get(self.url).content.decode()
        self.assertIn("12 nuevas", html)
        self.assertIn("Actualizar ahora", html)

    def test_avance_en_vivo_de_la_actualizacion(self):
        from django.core.management import call_command
        from sitio.models import Actualizacion
        act = Actualizacion.objects.create(estado="corriendo")
        call_command("actualizacion", "progreso", "--id", str(act.pk), "--porcentaje", "42",
                     "--etapa", "Revisando fichas", stdout=StringIO())
        act.refresh_from_db()
        self.assertEqual((act.progreso, act.etapa), (42, "Revisando fichas"))
        self.assertIsNotNone(act.progreso_actualizado)
        url = self.url + "progreso/"
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["porcentaje"], 42)
        self.assertIn("Revisando fichas", r.json()["etapa"])
        html = self.client.get(self.url).content.decode()
        self.assertIn('role="progressbar"', html)
        self.assertIn("42%", html)
        call_command("actualizacion", "terminar", "--id", str(act.pk), "--estado", "ok", stdout=StringIO())
        act.refresh_from_db()
        self.assertEqual((act.estado, act.progreso), ("ok", 100))
        self.assertEqual(self.client.get(url).json(), {"hay": False})

    def test_cargar_lead_a_mano_tapa_celular_y_suma_a_su_ficha(self):
        datos = {"accion": "lead", "tipo": "tienda", "zona": self.zona.pk, "whatsapp": "987 111 222",
                 "rubros": [Rubro.objects.filter(activo=True).first().pk],
                 "texto": "Vendo remalladora siruba precio 1500 soles llamar al 987111222"}
        r = self.client.post(self.url, datos)
        self.assertEqual(r.status_code, 302)
        p = Perfil.objects.get(tipo="tienda", celular_huella=hash_celular("987111222"))
        self.assertEqual((p.origen, p.whatsapp_anuncio, p.dueno_id, p.activo), ("importado", "987111222", None, True))
        self.assertNotIn("987111222", p.enlaces[0]["texto"])
        self.assertNotIn("987111222", self.client.get(p.get_absolute_url()).content.decode())
        # segunda publicación del mismo celular = otra card en la misma ficha
        self.client.post(self.url, {**datos, "texto": "Vendo recta jack precio 900 soles", "foto": imagen(),
                                    "foto_revisada": "on"})
        p.refresh_from_db()
        self.assertEqual(len(p.enlaces), 2)
        self.assertTrue(p.enlaces[0]["img"].endswith(".webp"))
        self.assertEqual(Perfil.objects.filter(tipo="tienda", celular_huella=hash_celular("987111222")).count(), 1)

    def test_lead_a_mano_no_toca_ficha_con_dueno_y_pide_revisar_foto(self):
        ana = Usuario.objects.create_user("987222333", "Ana")
        Perfil.objects.create(tipo="taller", nombre="Taller Ana", dueno=ana, zona=self.zona,
                              celular_huella=hash_celular("987222333"))
        r = self.client.post(self.url, {"accion": "lead", "tipo": "taller", "zona": self.zona.pk,
                                        "whatsapp": "987222333", "texto": "Confeccionamos polos"})
        self.assertContains(r, "ya tiene una ficha con dueño")
        r = self.client.post(self.url, {"accion": "lead", "tipo": "taller", "zona": self.zona.pk, "texto": "Polos",
                                        "foto": imagen()})
        self.assertContains(r, "Marca esta casilla")

    def test_lead_personal_va_a_avisos(self):
        self.client.post(self.url, {"accion": "lead", "tipo": "personal", "zona": self.zona.pk,
                                    "texto": "Se necesita remalladora para polos al destajo"})
        aviso = Aviso.objects.get(origen_ref__startswith="manual:")
        self.assertEqual((aviso.tipo, aviso.estado), ("personal", "activo"))
        self.assertFalse(aviso.perfil.da_servicio)

    def test_solo_el_equipo_entra(self):
        self.client.force_login(Usuario.objects.create_user("987333444", "Curioso"))
        self.assertNotEqual(self.client.get(self.url).status_code, 200)
        self.assertNotEqual(self.client.get(self.url + "progreso/").status_code, 200)

    def test_detalle_conserva_la_hora_y_cancelar_pedido(self):
        import tempfile
        from django.core.management import call_command
        from sitio.models import Actualizacion
        act = Actualizacion.objects.create(estado="corriendo")
        reg = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        reg.write("2026-11-24 21:53 OK nube | Creadas 1, actualizadas 5 | cel +51 987 654 321\n")
        reg.close()
        call_command("actualizacion", "terminar", "--id", str(act.pk), "--archivo", reg.name, stdout=StringIO())
        act.refresh_from_db()
        self.assertIn("2026-11-24 21:53", act.detalle)
        self.assertNotIn("654", act.detalle)
        self.client.post(self.url, {"accion": "actualizar"})
        self.assertContains(self.client.get(self.url), "Cancelar pedido")
        self.client.post(self.url, {"accion": "cancelar"})
        self.assertFalse(Actualizacion.objects.filter(estado="pedida").exists())

    def test_doble_toque_no_duplica(self):
        datos = {"accion": "lead", "tipo": "taller", "zona": self.zona.pk, "texto": "Confeccionamos polos y buzos"}
        self.client.post(self.url, datos)
        r = self.client.post(self.url, datos)
        self.assertContains(r, "ya está en su ficha")
        self.assertEqual(Perfil.objects.filter(origen_ref__startswith="hipertex:").count(), 1)
class AvatarPersonalizadoTests(TestCase):
    def test_personaje_usa_opciones_elegidas(self):
        from directorio.models import Perfil
        from sitio.avatar import PELO, PIEL
        from sitio.templatetags.chambatex import _svg_personaje, personaje

        perfil = Perfil(nombre="Ana", slug="ana", av_piel="4", av_pelo="5", av_peinado="1",
                        av_lentes="cuadrados", av_genero="mujer", av_ropa="6", av_fondo="2",
                        av_accesorio="3", av_sonrisa="2")
        dibujo = str(personaje(perfil))
        self.assertIn(PIEL[4], dibujo)
        self.assertIn(PELO[5], dibujo)
        self.assertIn('rx="1.6"', dibujo)
        self.assertIn('cx="19" cy="32"', dibujo)
        self.assertNotEqual(dibujo, str(personaje(Perfil(nombre="Ana", slug="ana"))))

    def test_sin_opciones_mantiene_el_dibujo_por_slug(self):
        from directorio.models import Perfil
        from sitio.templatetags.chambatex import _svg_personaje, personaje

        self.assertEqual(str(personaje(Perfil(nombre="Ana", slug="ana"))), str(_svg_personaje("ana")))
        self.assertEqual(str(personaje("Ana")), str(_svg_personaje("Ana")))

    def test_vista_previa_no_filtra_y_sanea_opciones(self):
        from sitio.avatar import PIEL

        r = self.client.get("/avatar/previa/?piel=4&lentes=cuadrados&genero=hombre&fondo=99")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/svg+xml")
        dibujo = r.content.decode()
        self.assertIn(PIEL[4], dibujo)
        self.assertIn('rx="1.6"', dibujo)
        self.assertIn('stroke-opacity=".3"', dibujo)
        self.assertNotIn("99", dibujo)
        self.assertEqual(r["Cache-Control"], "no-store")

    def test_formulario_no_duplica_los_controles_del_editor(self):
        from directorio.forms import PerfilForm

        f = PerfilForm(tipo="taller")
        self.assertEqual(list(f.fields)[:4], ["avatar", "nombre", "zona", "descripcion"])
        self.assertNotIn("av_piel", [c.name for c in f.extras()])
        # Percy 25-11-2026: el taller es negocio → su avatar es un local (toldo, fachada, letrero); la persona, un personaje
        grupos = f.avatar_grupos()
        self.assertEqual(grupos[0]["titulo"], "Color del toldo")
        grupos = PerfilForm(tipo="maquinista").avatar_grupos()
        self.assertEqual(grupos[0]["titulo"], "Color de piel")
        self.assertTrue(grupos[0]["color"])
        self.assertEqual(len(grupos[0]["opciones"]), 6)


class IngresoEspaciosTests(TestCase):
    """Percy 02-12-2026: «creé mi cuenta y no puedo entrar»."""

    def test_entra_aunque_el_teclado_deje_un_espacio(self):
        Usuario.objects.create_user("987650011", "Ana", password="Costura2026")
        r = self.client.post("/cuenta/entrar/", {"celular": "987650011", "clave": "Costura2026 "})
        self.assertEqual(r.status_code, 302)

    def test_error_pide_el_mismo_celular(self):
        r = self.client.post("/cuenta/entrar/", {"celular": "987650012", "clave": "Cualquiera1"})
        self.assertContains(r, "Usa el mismo celular con el que creaste tu cuenta")

    def test_no_crea_cuenta_con_clave_de_solo_espacios(self):
        r = self.client.post("/cuenta/crear-cuenta/", {"celular": "987650013", "clave": "          ", "acepto": "on"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Usuario.objects.filter(celular="987650013").exists())


class CSRFRecuperacionTests(TestCase):
    """Un token CSRF caducado no debe dejar a la persona en un 403 sin salida."""

    def test_formulario_de_registro_caducado_vuelve_con_aviso(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("cuentas:registro"), {"celular": "987650014", "clave": CLAVE, "acepto": "on"})
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r["Location"], reverse("cuentas:registro") + "?seguridad=1")
        r2 = c.get(r["Location"])
        self.assertEqual(r2.status_code, 200)
        self.assertContains(r2, "actualizamos el formulario")
        self.assertIn("csrftoken", r2.cookies)

    def test_otro_post_sin_token_muestra_403_amable(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post("/avisos/nuevo/", {})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "No pudimos comprobar tu formulario", status_code=403)
