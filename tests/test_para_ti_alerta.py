"""Percy 14-12-2026: «Para ti» recomienda lo que de verdad sirve, y plan «Alerta al toque» (S/ 5) con lista de difusión."""
import io
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos import alertas, servicios
from avisos.models import Aviso, Pago, PedidoVisto, Plan, Suscripcion
from cuentas.models import Usuario
from directorio.models import Especialidad, Perfil, Prenda, Zona
from sitio import novedades, recomendar
from sitio.models import Configuracion


def _cat(modelo, slug, nombre):
    return modelo.objects.get_or_create(slug=slug, defaults={"nombre": nombre})[0]


class OficioDelTextoTests(SimpleTestCase):
    def test_avisos_reales(self):
        for texto, esperado in [
            ("Un rectero para pretinar shorts", {"rectista"}),
            ("Necesito costureras para trabajar en gamarra", {"rectista"}),
            ("Se nesecita costureros Remalladores para cerrado costado", {"remalladora"}),
            ("SE NECESITA REMALLADOR Y COSTURERO FULL JEANS", {"remalladora", "rectista"}),
            ("Necesito costurer@s para mañana", {"rectista"}),
            ("Se nesecita recter@ pago semanal", {"rectista"}),
            ("manejo de recubridora recta y remalle", {"rectista", "remalladora", "recubierto"}),
            ("Busco habilitadora para taller de jeans", {"ayudante-de-costura"}),
            ("Se necesita cortador para polos", {"cortador"}),
            ("Para todos los que quieran trabajar", set()),  # «todos» no es «todista»
            ("Taller busca personal en San Martín de Porres", set()),
            ("correcta presentación", set()),
        ]:
            self.assertEqual(recomendar.oficios_de_texto(texto), esperado, texto)

    def test_lo_que_no_es_servicio(self):
        for t in ("En venta recta comodo 550 soles", "SE VENDE MÁQUINA BORDADORA", "BUSCO EMPLEO DE MEDIO TIEMPO",
                  "Máquina de coser Singer 316", "Algún taller libre en Gamarra para camisas"):
            self.assertFalse(recomendar.es_servicio(mock.Mock(titulo=t)), t)
        for t in ("Realizo servicio de ojal y botón", "Técnico en bordadoras computarizadas", "Taller disponible en santa Anita"):
            self.assertTrue(recomendar.es_servicio(mock.Mock(titulo=t)), t)


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.recta, self.remalle = _cat(Especialidad, "rectista", "Rectista"), _cat(Especialidad, "remalladora", "Remalladora")
        self.comas, self.ves, self.olivos = (_cat(Zona, "comas", "Comas"), _cat(Zona, "villa-el-salvador", "Villa El Salvador"),
                                             _cat(Zona, "los-olivos", "Los Olivos"))
        self.m = Usuario.objects.create_user("955300001", "Ana", rol="maquinista", celular_verificado=True)
        Usuario.objects.filter(pk=self.m.pk).update(creado=timezone.now() - timedelta(days=30))
        self.m.refresh_from_db()
        self.perfil = Perfil.objects.create(tipo="maquinista", nombre="Ana", dueno=self.m, especialidad=self.remalle, zona=self.comas)

    def taller(self, n, busca=()):
        p = Perfil.objects.create(tipo="taller", nombre=f"Taller {n}")
        p.busca_personal.set(busca)
        return p

    def aviso(self, titulo, zona=None, horas=1, perfil=None, detalle=""):
        perfil = perfil or self.taller(titulo)  # sin ficha ni autor el aviso no se publica
        a = Aviso.objects.create(tipo="personal", titulo=titulo, detalle=detalle or titulo, zona=zona, perfil=perfil,
                                 vence=timezone.now() + timedelta(days=10))
        Aviso.objects.filter(pk=a.pk).update(creado=timezone.now() - timedelta(hours=horas))
        return a

    def titulos(self):
        return [i["titulo"] for i in novedades.secciones(self.m)[0]["items"]]


class FiltroTests(Base):
    def test_manda_el_texto_y_no_la_ficha_del_taller(self):
        t = self.taller(1, [self.remalle])
        self.aviso("Se necesita rectero para shorts", perfil=t)
        self.assertEqual(self.titulos(), [])
        self.aviso("Taller busca personal", perfil=t)  # no nombra oficio: ahí sí vale la ficha
        self.assertEqual(self.titulos(), ["Taller busca personal"])

    def test_primero_su_zona_luego_cerca_luego_lejos(self):
        self.aviso("Remalladora lejos", self.ves, 1)
        self.aviso("Remalladora cerca", self.olivos, 3)
        self.aviso("Remalladora en su zona", self.comas, 5)
        self.assertEqual(self.titulos(), ["Remalladora en su zona", "Remalladora cerca", "Remalladora lejos"])
        self.client.force_login(self.m)
        self.assertContains(self.client.get("/para-ti/"), "Comas (tu zona)")

    def test_no_repite_el_mismo_aviso(self):
        t = self.taller(1)
        self.aviso("Busco remalladora", perfil=t, horas=1)
        self.aviso("Busco remalladora urgente", perfil=t, horas=3)
        self.aviso("Busco remalladora", perfil=self.taller(2), horas=2)  # otro taller: no es repetido
        self.assertEqual(len(self.titulos()), 2)

    def test_lo_nuevo_no_dice_reciente(self):
        self.aviso("Busco remalladora")
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Busco remalladora")
        self.assertNotContains(r, "nov-badge-ant")

    def test_ficha_del_mismo_tipo_que_su_rol(self):
        Perfil.objects.filter(pk=self.perfil.pk).delete()
        Perfil.objects.create(tipo="taller", nombre="Taller de Ana", dueno=self.m)
        mia = Perfil.objects.create(tipo="maquinista", nombre="Ana", dueno=self.m, especialidad=self.recta)
        self.assertEqual(novedades.perfil_de(self.m), mia)

    def test_ropa_deportiva_y_bebe_coinciden(self):
        u = Usuario.objects.create_user("955300002", "Taller", rol="taller")
        p = Perfil.objects.create(tipo="taller", nombre="T", dueno=u)
        p.prendas.set([_cat(Prenda, "ropa-deportiva", "Ropa deportiva"), _cat(Prenda, "bebe-y-ninos", "Bebé y niños")])
        for i, pr in enumerate(("deportiva", "bebé/niños", "casacas")):
            PedidoVisto.objects.create(prendas=pr, whatsapp="987654321", publicado=timezone.now(), ref=f"x{i}")
        s = novedades.secciones(u, timezone.now() - timedelta(days=1))[0]
        self.assertEqual(s["n"], 2)


class LoMioTests(Base):
    def test_sin_oficio_lo_pregunta_y_al_guardar_filtra(self):
        Perfil.objects.filter(pk=self.perfil.pk).update(especialidad=None)
        self.aviso("Busco remalladora")
        self.aviso("Busco rectista")
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "¿Qué oficio haces?")
        self.assertContains(r, "Busco rectista")
        r = self.client.post("/para-ti/lo-mio/", {"op": [self.remalle.pk, "99999", "x", "²"]}, follow=True)
        self.assertContains(r, "Busco remalladora")
        self.assertNotContains(r, "Busco rectista")
        self.assertContains(r, "Cambiar mis oficios")

    def test_conserva_el_principal_y_rechaza_vacio(self):
        self.client.force_login(self.m)
        self.client.post("/para-ti/lo-mio/", {"op": [self.recta.pk, self.remalle.pk]})
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.especialidad, self.remalle)
        self.assertEqual(list(self.perfil.otros_oficios.all()), [self.recta])
        self.client.post("/para-ti/lo-mio/", {})
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.especialidad, self.remalle)

    def test_pide_cuenta_y_post(self):
        self.assertEqual(self.client.post("/para-ti/lo-mio/").status_code, 302)
        self.client.force_login(self.m)
        self.assertEqual(self.client.get("/para-ti/lo-mio/").status_code, 405)


class AlertaTests(Base):
    def setUp(self):
        super().setUp()
        self.plan = Plan.objects.get(codigo=alertas.PLAN_ALERTA)

    def abrir(self, numero="999888777"):
        c = Configuracion.actual()
        c.whatsapp_alertas = numero
        c.save()

    def pagar(self, usuario=None):
        p = Pago.objects.create(usuario=usuario or self.m, plan=self.plan, monto=5, captura="pagos/x.webp")
        return servicios.aprobar_pago(p)

    def test_sin_numero_no_se_vende_solo_se_anota(self):
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Anótame")
        self.assertNotContains(r, "/avisos/planes/alerta-al-toque/pagar/")
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")
        self.assertNotContains(self.client.get("/avisos/planes/"), "Alerta al toque")

    def test_con_numero_se_vende_solo_al_maquinista_con_oficio(self):
        self.abrir()
        self.client.force_login(self.m)
        self.assertContains(self.client.get("/para-ti/"), "Activar por S/ 5.00")
        r = self.client.get("/avisos/planes/alerta-al-toque/pagar/")
        self.assertContains(r, "1 resumen al día por WhatsApp")
        self.assertNotContains(r, "0 avisos")
        self.assertContains(self.client.get("/avisos/planes/"), "Alerta al toque")
        Perfil.objects.filter(pk=self.perfil.pk).update(especialidad=None)
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")
        t = Usuario.objects.create_user("955300009", "Taller", rol="taller")
        self.client.force_login(t)
        self.assertNotContains(self.client.get("/avisos/planes/"), "Alerta al toque")
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")

    def test_no_cuenta_como_ilimitado(self):
        self.pagar()
        self.assertIsNotNone(alertas.alerta_vigente(self.m))
        self.assertFalse(servicios.plan_pagado_vigente(self.m))
        self.assertFalse(servicios.suscripciones_vigentes(self.m).exists())
        self.assertEqual(servicios.plan_prueba().codigo, "ilimitado")
        self.assertIsNone(servicios.cupo(self.m).suscripcion)

    def test_renovar_suma_los_dias(self):
        primera = self.pagar()
        segunda = self.pagar()
        self.assertAlmostEqual((segunda.vence - primera.vence).days, 30, delta=1)

    def test_activa_dice_que_guarde_el_numero(self):
        self.abrir()
        self.pagar()
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "999 888 777")
        self.assertContains(r, "Activa hasta el")
        self.assertNotContains(r, "Renovar por")
        Suscripcion.objects.update(vence=timezone.now() + timedelta(days=2))
        self.assertContains(self.client.get("/para-ti/"), "Renovar por S/ 5.00")

    def test_resumen_por_oficio_sin_celulares_y_una_vez_al_dia(self):
        import tempfile
        from pathlib import Path
        self.aviso("Busco remalladora en taller", self.comas)
        self.aviso("Busco rectista", self.comas)
        self.aviso("Remalladora de hace dos días", self.comas, horas=50)
        out = io.StringIO()
        call_command("resumen_alertas", "--forzar", stdout=out)
        self.assertIn("nadie tiene la alerta", out.getvalue())
        self.pagar()
        with tempfile.TemporaryDirectory() as d, self.settings(BASE_DIR=Path(d)), \
                mock.patch("sitio.notificaciones.avisar_telegram", return_value=True) as enviar, \
                mock.patch("avisos.management.commands.resumen_alertas.HORA_DESDE", 0):
            call_command("resumen_alertas", stdout=io.StringIO())
            call_command("resumen_alertas", stdout=io.StringIO())
        self.assertEqual(enviar.call_count, 2)  # cabecera + lista de remalladoras
        cabecera, lista = (c[0][0] for c in enviar.call_args_list)
        self.assertIn("Remalladora: 1 persona(s), 1 chamba(s)", cabecera)
        self.assertIn("Agregar a las listas: 1", cabecera)
        self.assertIn("Busco remalladora en taller (Comas)", lista)
        self.assertNotIn("rectista", lista)
        self.assertNotIn("955300001", cabecera + lista)

    def test_admin_dice_la_lista(self):
        from django.conf import settings
        self.pagar()
        self.client.force_login(Usuario.objects.create_superuser("955300010", "Equipo", password="x-clave-larga-1"))
        r = self.client.get(f"/{settings.ADMIN_RUTA}/avisos/suscripcion/?plan__codigo=alerta-al-toque")
        self.assertContains(r, "Remalladora · 955300001")
