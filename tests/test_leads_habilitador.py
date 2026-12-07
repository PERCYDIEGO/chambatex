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
