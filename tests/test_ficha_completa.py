"""Claude 07-12-2026 (Percy): ficha completa en el Directorio, «Lo que busca ahora», atajo Busco máquina,
«Busco taller (clientes)» en Avisos, marco dorado de destacados y fecha con hora en los avisos."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.forms import PerfilForm
from directorio.models import Perfil, Tipo, Zona


class FichaCompletaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955000777", "Taller Sol", rol="taller", celular_verificado=True)
        self.p = Perfil.objects.create(tipo=Tipo.TALLER, nombre="Taller Sol", dueno=self.u, zona=self.zona,
                                       verificado=True, descripcion="Somos un taller de polos.", trabajadores=8,
                                       direccion="Jr. Prueba 123", mostrar_direccion=False)

    def test_descripcion_que_parece_aviso_se_rechaza(self):
        f = PerfilForm({"nombre": "X", "zona": self.zona.pk, "descripcion": "Se necesita costurera urgente"}, tipo=Tipo.TALLER)
        f.is_valid()
        self.assertIn("descripcion", f.errors)
        self.assertIn("trabajadores", f.fields)
        self.assertIn("Así se ve una buena descripción", f.fields["descripcion"].help_text)
        ok = PerfilForm({"nombre": "X", "zona": self.zona.pk, "descripcion": "Atendemos pedidos urgentes en 24 h"}, tipo=Tipo.TALLER)
        ok.is_valid()
        self.assertNotIn("descripcion", ok.errors)  # QA: «urgente» en una descripción normal no es un aviso

    def test_ficha_muestra_trabajadores_y_oculta_direccion(self):
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, "8 personas trabajando")  # va en «Confianza» desde el 07-12-2026
        self.assertNotContains(r, "Jr. Prueba 123")
        Perfil.objects.filter(pk=self.p.pk).update(mostrar_direccion=True)
        self.assertContains(self.client.get(self.p.get_absolute_url()), "Jr. Prueba 123")

    def test_lo_que_busca_ahora(self):
        a = Aviso.objects.create(autor=self.u, perfil=self.p, tipo="trabajo", titulo="Busco clientes para polos",
                                 detalle="x", zona=self.zona, vence=timezone.now() + timedelta(days=5))
        r = self.client.get(self.p.get_absolute_url())
        self.assertContains(r, "Lo que busca ahora")
        self.assertContains(r, f"/avisos/{a.pk}/")

    def test_atajo_maquina_y_busco_taller(self):
        r = self.client.get("/")
        self.assertContains(r, "?tipo=venta&amp;categoria=maquina")
        self.assertContains(self.client.get("/avisos/"), "Busco taller (clientes)")

    def test_aviso_con_hora_y_destacado_dorado(self):
        Aviso.objects.create(autor=self.u, tipo="servicio", titulo="Ofrezco remalle", detalle="x", zona=self.zona,
                             vence=timezone.now() + timedelta(days=5), destacado_hasta=timezone.now() + timedelta(days=3))
        r = self.client.get("/avisos/").content.decode()
        self.assertIn("card-destacada", r)
        self.assertRegex(r, r"Publicado el <time[^>]*>[^<]*, \d{1,2}:\d{2} [ap]")
