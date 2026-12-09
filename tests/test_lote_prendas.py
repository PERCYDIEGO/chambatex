"""Claude 09-12-2026 (council UX): el lote de prendas en Publicar nunca se enviaba (casillas fuera del <form>)."""
from django.test import TestCase

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.models import Prenda, Zona


class LotePrendasTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955000778", "Ana Taller", rol="taller", celular_verificado=True)
        self.client.force_login(self.u)

    def test_casillas_dentro_del_formulario(self):
        html = self.client.get("/avisos/nuevo/").content.decode()
        form = html[html.index('<form method="post" class="form"'):html.index("</form>", html.index('<form method="post" class="form"'))]
        if Prenda.objects.filter(activo=True).exists():
            self.assertIn('name="prendas"', form)
        self.assertNotIn('name="lote"', html)

    def test_sin_prendas_publica_un_aviso_normal(self):
        r = self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Busco remalladorista", "zona": self.zona.pk,
                                                "detalle": "Turno día"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        self.assertEqual(Aviso.objects.filter(autor=self.u).count(), 1)

    def _post_dos(self):
        prendas = list(Prenda.objects.filter(activo=True)[:2])
        if len(prendas) < 2:
            self.skipTest("sin prendas")
        return self.client.post("/avisos/nuevo/", {"tipo": "personal", "titulo": "Busco costurera", "zona": self.zona.pk,
                                                   "detalle": "Turno día", "prendas": [p.pk for p in prendas]})

    def test_gratis_con_dos_prendas_avisa_el_cupo(self):
        r = self._post_dos()
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Solo tienes cupo para 1 aviso")
        self.assertEqual(Aviso.objects.filter(autor=self.u).count(), 0)

    def test_con_paquete_crea_dos_avisos_del_mismo_lote(self):
        from datetime import timedelta
        from django.utils import timezone
        from avisos.models import Plan, Suscripcion
        plan = Plan.objects.filter(precio__gt=0).first() or Plan.objects.create(codigo="paq-qa", nombre="Paquete", precio=10, avisos=5, beneficios="x")
        Suscripcion.objects.create(usuario=self.u, plan=plan, avisos_restantes=5, vence=timezone.now() + timedelta(days=30))
        r = self._post_dos()
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        avisos = Aviso.objects.filter(autor=self.u)
        self.assertEqual(avisos.count(), 2)
        self.assertEqual(avisos.values("lote_id").distinct().count(), 1)
        self.assertEqual(avisos.exclude(prenda=None).count(), 2)
