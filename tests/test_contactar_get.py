"""Claude 09-12-2026 (council embudo): volver de entrar/crear cuenta a /contactar/... con GET daba 405 en blanco."""
from django.test import TestCase

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.models import Contacto, Perfil, Zona


class ContactarGetTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.filter(activo=True).first()
        dueno = Usuario.objects.create_user("955000901", "Taller Uno", rol="taller", celular_verificado=True)
        self.perfil = Perfil.objects.create(tipo="taller", nombre="Taller Uno", dueno=dueno, zona=self.zona)
        self.aviso = Aviso.objects.create(autor=dueno, tipo="personal", titulo="Busco remalladorista", detalle="Turno día",
                                          zona=self.zona)
        self.u = Usuario.objects.create_user("955000902", "Ana Maquinista", rol="maquinista", celular_verificado=True)

    def test_get_ficha_muestra_boton_y_no_gasta(self):
        self.client.force_login(self.u)
        r = self.client.get(f"/contactar/ficha/{self.perfil.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Listo, ya puedes escribirle")
        self.assertContains(r, 'method="post"')
        self.assertNotContains(r, "wa.me")  # el celular nunca va en el HTML
        self.assertEqual(Contacto.objects.count(), 0)

    def test_get_aviso_muestra_postular(self):
        self.client.force_login(self.u)
        r = self.client.get(f"/contactar/aviso/{self.aviso.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Postular por WhatsApp")
        self.assertEqual(Contacto.objects.count(), 0)

    def test_post_sigue_abriendo_whatsapp(self):
        self.client.force_login(self.u)
        r = self.client.post(f"/contactar/ficha/{self.perfil.pk}/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith("https://wa.me/51"))

    def test_sin_sesion_pide_entrar(self):
        r = self.client.get(f"/contactar/aviso/{self.aviso.pk}/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/entrar", r["Location"]) if "/cuenta/entrar" in r["Location"] else self.assertIn("next=", r["Location"])


class BuscarNoMandaTodoAMaquinasTests(TestCase):
    """Claude 09-12-2026 (council arquitectura): prendas, zonas y «busco taller» no deben caer en máquinas en venta."""
    def test_palabras_de_cliente(self):
        for q in ("polos", "jeans", "gamarra", "busco taller", "estampado"):
            loc = self.client.get("/buscar/", {"q": q})["Location"]
            self.assertNotIn("categoria=maquina", loc, q)
            self.assertNotIn("/maquinas/", loc, q)

    def test_maquina_sigue_yendo_a_maquinas(self):
        self.assertIn("/maquinas/", self.client.get("/buscar/", {"q": "remalladora"})["Location"])


class AvisosSeoPorTipoTests(TestCase):
    def test_titulo_y_canonical_por_tipo(self):
        r = self.client.get("/avisos/", {"tipo": "personal"})
        self.assertContains(r, "Trabajo de costurera y maquinista")
        self.assertContains(r, 'rel="canonical" href="http://testserver/avisos/?tipo=personal"')
        r = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina"})
        self.assertContains(r, "Máquinas de coser industriales en venta")
        self.assertContains(r, "?tipo=venta&amp;categoria=maquina")


class FiltroGruposMaquinaTests(TestCase):
    """Percy 09-12-2026: «Recta» filtra (antes mostraba todo) y se despliega en mecánica / automática."""
    def setUp(self):
        from directorio.models import TipoMaquina
        zona = Zona.objects.filter(activo=True).first()
        u = Usuario.objects.create_user("955000951", "Vende Uno", rol="taller", celular_verificado=True)
        self.auto = Aviso.objects.create(autor=u, tipo="venta", categoria="maquina", titulo="Recta Jack A4", detalle="x",
                                         zona=zona, tipo_maquina=TipoMaquina.objects.get(slug="recta-automatica"))
        self.meca = Aviso.objects.create(autor=u, tipo="venta", categoria="maquina", titulo="Recta Juki", detalle="x",
                                         zona=zona, tipo_maquina=TipoMaquina.objects.get(slug="recta-mecanica"))
        self.reme = Aviso.objects.create(autor=u, tipo="venta", categoria="maquina", titulo="Remalladora", detalle="x",
                                         zona=zona, tipo_maquina=TipoMaquina.objects.get(slug="remalladora-4-hilos"))

    def test_padre_filtra_a_sus_hijos(self):
        r = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina", "tipo_maquina": "recta"})
        self.assertContains(r, f"/avisos/{self.auto.pk}/")
        self.assertContains(r, f"/avisos/{self.meca.pk}/")
        self.assertNotContains(r, f"/avisos/{self.reme.pk}/")

    def test_grupo_desplegable(self):
        html = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina"}).content.decode()
        self.assertIn('class="opcion-abrir" data-grupo="tipo_maquina-recta" aria-expanded="false"', html)
        self.assertRegex(html, r'data-padre="tipo_maquina-recta" hidden')
        html = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina", "tipo_maquina": "recta-mecanica"}).content.decode()
        self.assertIn('data-grupo="tipo_maquina-recta" aria-expanded="true"', html)
        self.assertNotRegex(html, r'data-padre="tipo_maquina-recta" hidden')

    def test_sin_decir_los_hilos(self):
        from directorio.models import TipoMaquina
        sin = Aviso.objects.create(autor=self.auto.autor, tipo="venta", categoria="maquina", titulo="Remalladora Siruba",
                                   detalle="x", zona=self.auto.zona, tipo_maquina=TipoMaquina.objects.get(slug="remalladora"))
        html = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina"}).content.decode()
        self.assertIn('value="remalladora~solo"', html)
        self.assertIn("Sin decir los hilos", html)
        r = self.client.get("/avisos/", {"tipo": "venta", "categoria": "maquina", "tipo_maquina": "remalladora~solo"})
        self.assertContains(r, f"/avisos/{sin.pk}/")
        self.assertNotContains(r, f"/avisos/{self.reme.pk}/")
        self.assertContains(r, "Remalladora (sin decir los hilos)")


class Avisos30DiasTests(TestCase):
    """Percy 09-12-2026: máquinas y personal importados se ven 30 días; los demás importados siguen en 7."""
    def test_vigencia_por_tipo(self):
        from datetime import timedelta
        from django.utils import timezone
        from directorio.models import Perfil
        zona = Zona.objects.filter(activo=True).first()
        perfil = Perfil.objects.create(tipo="tienda", nombre="Tienda X", zona=zona, origen="importado")
        hace = timezone.now() - timedelta(days=20)
        def nuevo(**k):
            return Aviso.objects.create(perfil=perfil, origen="importado", titulo="x", detalle="x", zona=zona,
                                        creado=hace, vence=hace + timedelta(days=30), **k)
        maq, per, ser = nuevo(tipo="venta", categoria="maquina"), nuevo(tipo="personal"), nuevo(tipo="servicio")
        Aviso.objects.filter(pk__in=[maq.pk, per.pk, ser.pk]).update(creado=hace)
        ids = set(Aviso.vigentes().values_list("pk", flat=True))
        self.assertIn(maq.pk, ids)
        self.assertIn(per.pk, ids)
        self.assertNotIn(ser.pk, ids)


class FiltroPadreConHijaTests(FiltroGruposMaquinaTests):
    def test_padre_y_variante_juntos_es_solo_la_variante(self):
        r = self.client.get("/avisos/?tipo=venta&categoria=maquina&tipo_maquina=recta&tipo_maquina=recta-automatica")
        self.assertContains(r, f"/avisos/{self.auto.pk}/")
        self.assertNotContains(r, f"/avisos/{self.meca.pk}/")


class MensajeSegunTipoTests(TestCase):
    """Percy 09-12-2026: «vi tu anuncio Recta automática Juki. Tengo experiencia… ¿Sigue el puesto?» estaba mal."""
    def test_textos(self):
        from directorio.contacto import texto_aviso
        def t(tipo, titulo, categoria=""):
            return texto_aviso(Aviso(tipo=tipo, titulo=titulo, categoria=categoria))
        venta = t("venta", "Recta automática Juki", "maquina")
        self.assertIn("vendes «Recta automática Juki»", venta)
        self.assertNotIn("puesto", venta)
        self.assertIn("¿Sigue el puesto?", t("personal", "Se busca rectista"))
        self.assertIn("Quiero cotizar", t("servicio", "Bordado computarizado"))
        self.assertIn("Tengo trabajo en mi taller", t("trabajo", "Remallador con experiencia"))
        self.assertIn("Tengo una que te puede servir", t("compra", "Busco recta"))
        self.assertIn("Tengo taller y puedo hacerlo", t("taller", "500 polos"))
        self.assertTrue(venta.endswith("(Te encontré en ChambaTex)"))
