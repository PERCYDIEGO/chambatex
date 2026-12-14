"""Percy 07-12-2026: «antes había más leads de habilitadores, ahora no los veo». Quien escribe «busco trabajo de
ayudante/habilitador» OFRECE su trabajo: debe pasar a Avisos como «Ofrece trabajo», no descartarse como si fuera un
taller que pide personal."""
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from avisos.management.commands.importar_avisos_leads import pide_personal
from avisos.models import Aviso
from directorio.models import Perfil, Tipo, Zona


class ReglaPidePersonalTests(TestCase):
    def test_quien_busca_trabajo_no_pide_personal(self):
        for t in ("busco trabajo fijo para ayudante de corte", "Busco chamba de habilitador",
                  "Necesito trabajo de remalladorista", "me ofrezco como ayudante"):
            self.assertFalse(pide_personal(t), t)

    def test_taller_que_pide_gente_sigue_siendo_personal(self):
        for t in ("Se busca ayudante de costura", "Buscamos habilitador con experiencia",
                  "Necesito costurera para trabajo en casa"):
            self.assertTrue(pide_personal(t), t)


class ImportarHabilitadorTests(TestCase):
    def _ficha(self, nombre, texto, tipo=Tipo.MAQUINISTA):
        hace = timezone.localtime() - timedelta(days=1)
        return Perfil.objects.create(
            tipo=tipo, nombre=nombre, zona=Zona.objects.filter(activo=True).first(), origen=Perfil.Origen.IMPORTADO,
            ultimo_anuncio=hace.date(),
            enlaces=[{"url": f"https://www.facebook.com/groups/1/posts/{abs(hash(nombre)) % 10**9}/", "red": "facebook",
                      "fecha": hace.strftime("%Y-%m-%d %H:%M"), "img": "", "texto": texto}])

    def test_habilitador_que_busca_trabajo_pasa_a_avisos(self):
        p = self._ficha("Habilitador en Gamarra", "busco trabajo fijo de habilitador o ayudante de corte, tengo experiencia")
        call_command("importar_avisos_leads", "--dias", "7", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        self.assertTrue(Aviso.objects.filter(perfil=p, tipo=Aviso.Tipo.TRABAJO).exists())


class FiltroOficioTrabajoTests(TestCase):
    """«Busco trabajo» filtra por oficio: rectista, remalladorista, muestrista, ayudante/habilitador…"""

    def test_filtra_por_oficio_principal_y_otros(self):
        from directorio.models import Especialidad
        zona = Zona.objects.filter(activo=True).first()
        hab = Especialidad.objects.get_or_create(slug="ayudante-de-costura", defaults={"nombre": "Ayudante / habilitador"})[0]
        rec = Especialidad.objects.get_or_create(slug="rectista", defaults={"nombre": "Rectista"})[0]
        ahora = timezone.now()
        p1 = Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre="Hab Uno", zona=zona, especialidad=hab, origen=Perfil.Origen.IMPORTADO)
        p2 = Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre="Rec Dos", zona=zona, especialidad=rec, origen=Perfil.Origen.IMPORTADO)
        p2.otros_oficios.add(hab)
        for p, t in ((p1, "Busco trabajo de habilitador"), (p2, "Busco trabajo de rectista")):
            Aviso.objects.create(tipo=Aviso.Tipo.TRABAJO, origen=Aviso.Origen.IMPORTADO, perfil=p, titulo=t, detalle=t,
                                 zona=zona, creado=ahora, vence=ahora + timedelta(days=14), estado=Aviso.Estado.ACTIVO)
        r = self.client.get("/avisos/?tipo=trabajo")
        self.assertContains(r, "Oficio")
        self.assertContains(r, "Ayudante / habilitador")
        r = self.client.get("/avisos/?tipo=trabajo&sabe=rectista")
        self.assertContains(r, "Busco trabajo de rectista")
        self.assertNotContains(r, "Busco trabajo de habilitador")
        r = self.client.get("/avisos/?tipo=trabajo&sabe=ayudante-de-costura")
        self.assertContains(r, "Busco trabajo de rectista")  # también hace de habilitador
        self.assertContains(r, "Busco trabajo de habilitador")


class FiltroOficioPersonalTests(TestCase):
    """«Busco personal» → Oficio «Ayudante / habilitador» trae solo los avisos que lo nombran."""

    def test_ayudante_solo_avisos_que_lo_nombran(self):
        from directorio.models import Especialidad
        zona = Zona.objects.filter(activo=True).first()
        hab = Especialidad.objects.get_or_create(slug="ayudante-de-costura", defaults={"nombre": "Ayudante / habilitador"})[0]
        rec = Especialidad.objects.get_or_create(slug="rectista", defaults={"nombre": "Rectista"})[0]
        t = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Taller Pide", zona=zona, origen=Perfil.Origen.IMPORTADO)
        t.busca_personal.add(hab, rec)
        ahora = timezone.now()
        for titulo in ("Se necesita habilitador", "Se necesita rectista"):
            Aviso.objects.create(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO, perfil=t, titulo=titulo,
                                 detalle=titulo, zona=zona, creado=ahora, vence=ahora + timedelta(days=14),
                                 estado=Aviso.Estado.ACTIVO)
        r = self.client.get("/avisos/?tipo=personal&oficio=ayudante-de-costura")
        self.assertContains(r, "Se necesita habilitador")
        self.assertNotContains(r, "Se necesita rectista")
        self.assertContains(self.client.get("/avisos/?tipo=personal"), "Ayudante / habilitador")
        t.busca_personal.clear()  # la sincronización rehace la ficha: el filtro igual los encuentra por el texto
        r = self.client.get("/avisos/?tipo=personal&oficio=ayudante-de-costura")
        self.assertContains(r, "Se necesita habilitador")
        self.assertNotContains(r, "Se necesita rectista")

    def test_importador_detecta_oficios_sin_maquina(self):
        from directorio.management.commands.importar_hipertex import OFICIOS_EN_TEXTO
        hallados = {s for rx, s in OFICIOS_EN_TEXTO if rx.search("Buscamos habilitadora y muestrista con experiencia")}
        self.assertEqual(hallados, {"ayudante-de-costura", "muestrista"})


class OficiosEscasos14DiasTests(TestCase):
    """Percy 07-12-2026: muestrista y ayudante/habilitador se ven 14 días. Percy 09-12-2026: todo aviso de personal
    importado se ve 30 días (ya incluye a los escasos)."""

    def test_vigencia(self):
        zona = Zona.objects.filter(activo=True).first()
        t = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Taller Diez Dias", zona=zona, origen=Perfil.Origen.IMPORTADO)
        hace = timezone.now() - timedelta(days=10)
        viejo = timezone.now() - timedelta(days=31)
        def crear(titulo, creado):
            return Aviso.objects.create(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO, perfil=t, titulo=titulo,
                                        detalle=titulo, zona=zona, creado=creado, vence=creado + timedelta(days=30),
                                        estado=Aviso.Estado.ACTIVO)
        muestrista, rectista, muy_viejo = crear("Se busca muestrista", hace), crear("Se busca rectista", hace), crear("Se busca habilitador", viejo)
        ids = set(Aviso.vigentes().values_list("pk", flat=True))
        self.assertIn(muestrista.pk, ids)
        self.assertIn(rectista.pk, ids)
        self.assertNotIn(muy_viejo.pk, ids)


class PalabrasSabeTests(TestCase):
    """13-12-2026: cada oficio de «Busco trabajo» filtra por sus palabras, no por letras sueltas."""

    def test_claves_reales_y_tuplas(self):
        from avisos.filtros import PALABRAS_SABE
        from directorio.models import Especialidad
        for slug, palabras in PALABRAS_SABE.items():
            self.assertIsInstance(palabras, tuple, slug)
            self.assertTrue(Especialidad.objects.filter(slug=slug).exists(), slug)

    def test_planchador_no_trae_a_todos(self):
        ahora = timezone.now()
        for t in ("Busco trabajo de planchador", "Busco trabajo de rectista"):
            p = Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre="Sin oficio", origen=Perfil.Origen.IMPORTADO)
            Aviso.objects.create(tipo=Aviso.Tipo.TRABAJO, origen=Aviso.Origen.IMPORTADO, perfil=p, titulo=t, detalle=t,
                                 creado=ahora, vence=ahora + timedelta(days=14), estado=Aviso.Estado.ACTIVO)
        r = self.client.get("/avisos/?tipo=trabajo&sabe=planchador")
        self.assertContains(r, "Busco trabajo de planchador")
        self.assertNotContains(r, "Busco trabajo de rectista")
