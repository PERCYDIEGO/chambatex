"""Claude 07-12-2026 (Percy): confianza en todas las fichas. Serie de cada máquina (en público solo los últimos 4),
lista «Tu ficha: X de N» para el dueño, bloque «Confianza», recordatorio semanal y verificación de clientes y marcas
(DNI; la marca además su ficha RUC)."""
import io
import shutil
import tempfile
from datetime import timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from avisos import servicios as avisos_srv
from avisos.models import Aviso
from cuentas.models import Usuario
from directorio import verificacion as verif
from directorio.forms import MaquinaPerfilForm
from directorio.models import MaquinaPerfil, Perfil, TipoMaquina, Tipo, Verificacion, Zona
from sitio import novedades
from sitio.models import Novedad

MEDIA = tempfile.mkdtemp()


def foto(nombre="f.jpg"):
    b = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(b, "JPEG")
    return SimpleUploadedFile(nombre, b.getvalue(), content_type="image/jpeg")


def pdf(nombre="ruc.pdf"):
    return SimpleUploadedFile(nombre, b"%PDF-1.4\n%%EOF", content_type="application/pdf")


@override_settings(MEDIA_ROOT=MEDIA)
class ConfianzaTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.zona = Zona.objects.filter(activo=True).first()
        self.recta = TipoMaquina.objects.get_or_create(nombre="Recta", defaults={"slug": "recta-prueba"})[0]
        self.u = Usuario.objects.create_user("955300001", "Taller Punta", rol="taller", celular_verificado=True)
        self.p = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Punta con estilo", dueno=self.u, zona=self.zona)

    # ---------- serie ----------
    def test_serie_se_normaliza_y_en_publico_solo_los_ultimos_4(self):
        m = MaquinaPerfil.objects.create(perfil=self.p, tipo=self.recta, cantidad=2, serie="jk-8821 4a ; JK88214A, zx 1234-99", foto="fichas/maquinas/recta.webp")
        self.assertEqual(m.serie, "JK88214A, ZX123499")
        self.assertEqual(m.series_publicas, ["…214A", "…3499"])
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, "Serie …214A, …3499")
        self.assertNotContains(r, "JK88214A")  # la serie completa nunca sale en la web

    def test_serie_repetida_en_otra_ficha_no_se_muestra(self):
        otro = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Otro", dueno=Usuario.objects.create_user("955300002", "Otro"))
        MaquinaPerfil.objects.create(perfil=otro, tipo=self.recta, serie="JK88214A")
        m = MaquinaPerfil.objects.create(perfil=self.p, tipo=self.recta, serie="jk88214a")
        self.assertTrue(m.serie_repetida)
        self.assertEqual(m.series_publicas, [])
        self.assertNotContains(self.client.get(self.p.get_absolute_url()), "…214A")

    def test_no_mas_series_que_maquinas(self):
        f = MaquinaPerfilForm(data={"tipo": self.recta.pk, "cantidad": 1, "serie": "AAAA1111, BBBB2222"})
        self.assertFalse(f.is_valid())
        self.assertIn("serie", f.errors)

    # ---------- lista del dueño y bloque público ----------
    def test_ficha_vacia_muestra_lo_que_falta(self):
        av = self.p.avance_ficha()
        self.assertEqual(av["listos"], 0)
        self.assertIn("maquinas", [d["clave"] for d in av["faltan"]])
        self.assertIn("verificado", [d["clave"] for d in av["faltan"]])
        r = self.client.get(self.p.get_absolute_url())  # visitante
        self.assertContains(r, "Confianza")
        self.assertContains(r, "Aún no verificó su local")
        self.assertContains(r, "lo que aún no muestra")
        self.assertNotContains(r, "Tu ficha: 0 de")
        self.client.force_login(self.u)  # dueño
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, f"Tu ficha: 0 de {av['total']} datos")
        self.assertContains(r, "Tus máquinas")

    def test_ficha_completa_y_verificada(self):
        self.p.descripcion, self.p.trabajadores, self.p.direccion = "Taller de polos.", 6, "Jr. Gamarra 100"
        self.p.latitud, self.p.longitud = "-12.060000", "-77.020000"
        self.p.avatar = foto("logo.jpg")
        self.p.save()
        MaquinaPerfil.objects.create(perfil=self.p, tipo=self.recta, serie="JK88214A", foto=foto("m.jpg"))
        self.p.fotos.create(imagen=foto("local.jpg"), tipo="local")
        Verificacion.objects.create(perfil=self.p, estado="aprobada", vence=timezone.now() + timedelta(days=30),
                                    tiene_direccion=True)
        av = Perfil.objects.get(pk=self.p.pk).avance_ficha()
        self.assertEqual(av["faltan"], [])
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, "Dirección verificada")
        self.assertContains(r, "6 personas")
        self.assertContains(r, "Serie …214A")

    # ---------- recordatorio semanal ----------
    def test_recordatorio_cuenta_una_vez_por_semana(self):
        sec = next(s for s in novedades.secciones(self.u) if s["clave"] == "confianza")
        self.assertGreater(sec["n"], 0)
        novedades.marcar_vistas(self.u)
        sec = next(s for s in novedades.secciones(self.u) if s["clave"] == "confianza")
        self.assertEqual(sec["n"], 0)  # sigue a la vista en «Para ti», pero la campanita ya no lo cuenta
        Novedad.objects.filter(usuario=self.u).update(ficha_recordada=timezone.now() - timedelta(days=8))
        sec = next(s for s in novedades.secciones(self.u) if s["clave"] == "confianza")
        self.assertGreater(sec["n"], 0)

    # ---------- clientes y marcas ----------
    def test_cliente_se_verifica_con_dni(self):
        c = Usuario.objects.create_user("955300010", "Ana Cliente", rol="cliente", celular_verificado=True)
        self.client.force_login(c)
        r = self.client.get(reverse("directorio:verificar"))
        self.assertContains(r, "Verifica tu cuenta")
        self.assertNotContains(r, "Recibo de luz")
        self.client.post(reverse("directorio:verificar"), {"doc_dni": [foto("dni.jpg")], "enviar": "1"})
        v = Verificacion.objects.get(usuario=c)
        self.assertIsNone(v.perfil_id)
        self.assertEqual(v.estado, "revision")
        verif.aprobar(v)
        v.refresh_from_db()
        self.assertTrue(v.sello_identidad)
        self.assertTrue(verif.usuario_verificado(c))
        aviso = avisos_srv.publicar(c, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Jersey.")
        self.assertContains(self.client.get(reverse("avisos:detalle", args=[aviso.pk])), "Cliente verificado")

    def test_marca_necesita_dni_y_ruc(self):
        m = Usuario.objects.create_user("955300011", "Marca Sol", rol="marca", celular_verificado=True)
        self.client.force_login(m)
        self.client.post(reverse("directorio:verificar"), {"doc_dni": [foto("dni.jpg")], "enviar": "1"})
        v = Verificacion.objects.get(usuario=m)
        self.assertEqual(v.estado, "borrador")  # falta el RUC
        self.client.post(reverse("directorio:verificar"), {"doc_ruc": [pdf()], "enviar": "1"})
        v.refresh_from_db()
        self.assertEqual(v.estado, "revision")
        verif.aprobar(v)
        v.refresh_from_db()
        self.assertTrue(v.sello_ruc)
        self.assertEqual([s["titulo"] for s in v.sellos], ["DNI revisado", "RUC revisado"])

    def test_cliente_sin_verificar_recibe_recordatorio(self):
        c = Usuario.objects.create_user("955300012", "Beto", rol="cliente")
        sec = next(s for s in novedades.secciones(c) if s["clave"] == "confianza")
        self.assertEqual(sec["items"][0]["url"], "/mi-ficha/verificar/")

    def test_cliente_no_puede_quitar_documentos_ajenos(self):
        c1 = Usuario.objects.create_user("955300013", "Uno", rol="cliente")
        c2 = Usuario.objects.create_user("955300014", "Dos", rol="cliente")
        v = verif.de_cuenta(c1)
        verif.agregar(v, "dni", [foto("dni.jpg")])
        doc = v.documentos.get()
        self.client.force_login(c2)
        self.assertEqual(self.client.post(reverse("directorio:verificar_quitar", args=[doc.pk])).status_code, 404)
        self.assertTrue(v.documentos.exists())

    # ---------- council 07-12 ----------
    def test_serie_libre_cuando_la_otra_ficha_la_borra(self):
        otro = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Otro", dueno=Usuario.objects.create_user("955300020", "Otro"))
        primera = MaquinaPerfil.objects.create(perfil=otro, tipo=self.recta, serie="JK88214A")
        m = MaquinaPerfil.objects.create(perfil=self.p, tipo=self.recta, serie="JK88214A")
        primera.refresh_from_db()
        self.assertTrue(m.serie_repetida and primera.serie_repetida)  # se marca en las dos fichas
        primera.delete()
        m.refresh_from_db()
        self.assertFalse(m.serie_repetida)
        self.assertEqual(m.series_publicas, ["…214A"])

    def test_serie_completa_es_una_por_maquina(self):
        MaquinaPerfil.objects.create(perfil=self.p, tipo=self.recta, cantidad=3, serie="AAAA1111, BBBB2222")
        serie = next(d for d in Perfil.objects.get(pk=self.p.pk).datos_ficha() if d["clave"] == "serie")
        self.assertFalse(serie["listo"])

    def test_sin_maquinas_no_pide_foto_ni_serie(self):
        claves = [d["clave"] for d in self.p.datos_ficha()]
        self.assertIn("maquinas", claves)
        self.assertNotIn("serie", claves)
        self.assertNotIn("fotos_maquinas", claves)


@override_settings(MEDIA_ROOT=MEDIA)
class EstructuraFichaTests(TestCase):
    """Percy 07-12-2026: la ficha con dueño muestra lo que debería tener según su tipo, aunque esté vacío, y sus datos
    van ANTES del aviso que publicó. Maquinista: foto trabajando y prendas; muestrista: grupo de muestras."""

    def setUp(self):
        cache.clear()
        from directorio.models import Especialidad
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955300101", "Taller Vacio", rol="taller", celular_verificado=True)
        self.p = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Punta vacia", dueno=self.u, zona=self.zona)
        self.muestrista = Especialidad.objects.get_or_create(slug="muestrista", defaults={"nombre": "Muestrista"})[0]

    def test_taller_vacio_muestra_su_estructura_antes_del_aviso(self):
        avisos_srv.publicar(self.u, tipo=Aviso.Tipo.PERSONAL, titulo="Costureros", detalle="Personal al destajo.", perfil=self.p)
        html = self.client.get(self.p.get_absolute_url()).content.decode()
        for texto in ("Datos del taller", "Personas que trabajan", "Capacidad", "Pedido mínimo",
                      "Aún no subió fotos del local, de las máquinas ni de sus trabajos"):
            self.assertIn(texto, html)
        self.assertNotIn("Máquinas del taller", html)
        self.assertIn("Aún no lo registró", html)
        self.assertLess(html.index("Datos del taller"), html.index("Costureros"))  # los datos van antes del aviso

    def test_dueno_ve_enlaces_para_completar(self):
        self.client.force_login(self.u)
        html = self.client.get(self.p.get_absolute_url()).content.decode()
        self.assertIn("Agregar mis máquinas", html)
        self.assertIn("Subir fotos", html)

    def test_muestrista_con_prendas_y_muestras(self):
        u = Usuario.objects.create_user("955300102", "Rosa Muestras", rol="maquinista")
        m = Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre="Rosa Muestras", dueno=u, zona=self.zona, especialidad=self.muestrista)
        self.assertTrue(m.es_muestrista)
        self.assertEqual([c for c, _, _ in m.galerias_tipo()], ["trabajando", "muestras", "trabajos"])
        claves = [d["clave"] for d in m.datos_ficha()]
        self.assertIn("muestras", claves)
        self.assertIn("trabajando", claves)
        self.assertIn("prendas", claves)
        html = self.client.get(m.get_absolute_url()).content.decode()
        for texto in ("Su perfil de muestrista", "Prendas que hace en muestra", "Máquinas que maneja",
                      "Aún no subió fotos trabajando, de sus muestras ni de sus trabajos"):
            self.assertIn(texto, html)
        # sube un grupo de muestras desde Mi ficha
        self.client.force_login(u)
        r = self.client.get(reverse("directorio:mi_ficha"))
        self.assertContains(r, "Muestras de prendas")
        self.assertContains(r, "¿En qué prendas eres experto?")

    def test_maquinista_sin_oficio_muestrista_no_pide_muestras(self):
        u = Usuario.objects.create_user("955300103", "Juan Recta", rol="maquinista")
        m = Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre="Juan Recta", dueno=u, zona=self.zona)
        self.assertNotIn("muestras", [c for c, _, _ in m.galerias_tipo()])
        self.assertEqual(m.titulo_estructura, "Su perfil de trabajo")

    def test_ficha_importada_sigue_igual(self):
        imp = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Importado", zona=self.zona, origen="importado")
        html = self.client.get(imp.get_absolute_url()).content.decode()
        self.assertNotIn("Datos del taller", html)
        self.assertNotIn("Aún no lo registró", html)
