"""Percy 03-12-2026, «ok»: (1) «Para ti» con lo nuevo de cada cuenta + avisos al celular, (2) reclamar ficha con números."""
import json
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from avisos.models import Aviso, PedidoVisto
from cuentas.models import Usuario
from directorio import gancho
from directorio.models import Contacto, Especialidad, Perfil, Prenda, VistaDia
from sitio import novedades
from sitio.models import Novedad, SuscripcionPush


def _pedido(prendas, horas=2, ref=None):
    return PedidoVisto.objects.create(prendas=prendas, whatsapp="987654321", publicado=timezone.now() - timedelta(hours=horas),
                                      ref=ref or f"r-{prendas}-{horas}")


class NovedadesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.polo = Prenda.objects.get_or_create(slug="polos", defaults={"nombre": "Polos"})[0]
        self.u = Usuario.objects.create_user("955200001", "Taller Uno", rol="taller", celular_verificado=True)
        self.u.creado = timezone.now() - timedelta(days=30)
        self.u.save(update_fields=["creado"])
        self.perfil = Perfil.objects.create(tipo="taller", nombre="Taller Uno", dueno=self.u)
        self.perfil.prendas.add(self.polo)
        # el recordatorio semanal de completar la ficha (07-12-2026) tiene su propia prueba en test_confianza
        Novedad.objects.create(usuario=self.u, ficha_recordada=timezone.now())

    def test_taller_ve_pedidos_de_sus_prendas_y_no_de_otras(self):
        _pedido("polos, shorts")
        _pedido("casacas")
        s = novedades.secciones(self.u)[0]
        self.assertEqual(s["clave"], "clientes")
        self.assertEqual(s["n"], 1)
        self.assertIn("polos", s["items"][0]["titulo"])

    def test_abrir_para_ti_marca_visto_y_la_campanita_baja_a_cero(self):
        _pedido("polos")
        self.client.force_login(self.u)
        html = self.client.get("/").content.decode()
        self.assertIn("Para ti: 1 novedad", html)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Busca taller para </span>Polos", html=False)  # 14-12-2026: card; a la vista solo la prenda
        self.assertContains(r, "/avisos/pedido/")  # lleva al detalle del pedido
        self.assertContains(r, "nov-nota")  # avisa del cupo (o de completar la ficha) antes de tocar
        self.assertTrue(Novedad.objects.filter(usuario=self.u, vistas_en__isnull=False).exists())
        self.assertEqual(novedades.contar(self.u), 0)
        self.assertNotIn("Para ti: 1 novedad", self.client.get("/").content.decode())

    def test_nunca_cuenta_mas_de_7_dias(self):
        _pedido("polos", horas=24 * 9)
        self.assertEqual(novedades.contar(self.u), 0)

    def test_maquinista_ve_chambas_de_su_oficio(self):
        recta = Especialidad.objects.get_or_create(slug="recta", defaults={"nombre": "Recta"})[0]
        Especialidad.objects.get_or_create(slug="remalladora", defaults={"nombre": "Remalladora"})
        m = Usuario.objects.create_user("955200002", "Ana", rol="maquinista", celular_verificado=True)
        Perfil.objects.create(tipo="maquinista", nombre="Ana", dueno=m, especialidad=recta)
        fin = timezone.now() + timedelta(days=10)
        Aviso.objects.create(tipo="personal", titulo="Se necesita recta", detalle="Para polos", vence=fin, autor=self.u)
        Aviso.objects.create(tipo="personal", titulo="Se necesita remalladora", detalle="Urgente", vence=fin, autor=self.u)
        s = novedades.secciones(m)[0]
        self.assertEqual(s["clave"], "chambas")
        self.assertEqual([i["titulo"] for i in s["items"]], ["Se necesita recta"])

    def test_para_ti_pide_cuenta(self):
        r = self.client.get("/para-ti/")
        self.assertEqual(r.status_code, 302)

    @override_settings(VAPID_PUBLICO="BExampleKey")
    def test_suscribir_y_quitar_avisos(self):
        self.client.force_login(self.u)
        self.assertContains(self.client.get("/para-ti/"), "Activar avisos")
        datos = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "x" * 87, "auth": "y" * 22}}
        r = self.client.post("/avisos-celular/activar/", json.dumps(datos), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SuscripcionPush.objects.filter(usuario=self.u).count(), 1)
        # http (no https) o claves raras: se rechaza
        for ep in ("http://x/y", "https://192.168.1.1/push", "https://fcm.googleapis.com.evil.com/x", "https://fcm.googleapis.com:8443/x"):
            malo = {"endpoint": ep, "keys": {"p256dh": "x" * 87, "auth": "y" * 22}}
            self.assertEqual(self.client.post("/avisos-celular/activar/", json.dumps(malo), content_type="application/json").status_code, 400, ep)
        for i in range(7):  # tope de 5 por cuenta: se borran las más viejas
            d = {"endpoint": f"https://fcm.googleapis.com/fcm/send/n{i}", "keys": {"p256dh": "x" * 87, "auth": "y" * 22}}
            self.client.post("/avisos-celular/activar/", json.dumps(d), content_type="application/json")
        self.assertEqual(SuscripcionPush.objects.filter(usuario=self.u).count(), 5)
        self.client.post("/avisos-celular/quitar/", json.dumps({"endpoint": "https://fcm.googleapis.com/fcm/send/n6"}), content_type="application/json")
        self.assertEqual(SuscripcionPush.objects.filter(usuario=self.u).count(), 4)
        self.client.post("/avisos-celular/quitar/", "{}", content_type="application/json")
        self.assertFalse(SuscripcionPush.objects.exists())

    @override_settings(VAPID_PUBLICO="")
    def test_sin_clave_no_ofrece_activar(self):
        self.client.force_login(self.u)
        self.assertNotContains(self.client.get("/para-ti/"), "data-push-activar")

    def test_service_worker_en_la_raiz(self):
        r = self.client.get("/sw.js")
        self.assertEqual(r["Service-Worker-Allowed"], "/")
        self.assertIn("showNotification", r.content.decode())

    def test_simular_envio_respeta_espera_entre_avisos(self):
        from io import StringIO

        from django.core.management import call_command
        _pedido("polos")
        SuscripcionPush.objects.create(usuario=self.u, endpoint="https://fcm.googleapis.com/fcm/send/1", p256dh="x" * 87, auth="y" * 22)
        out = StringIO()
        call_command("novedades", "enviar", "--simular", "--forzar-hora", stdout=out)
        self.assertEqual(json.loads(out.getvalue())["con_novedades"], 1)
        Novedad.objects.filter(usuario=self.u).update(avisado_en=timezone.now() - timedelta(hours=1))
        out = StringIO()
        call_command("novedades", "enviar", "--simular", "--forzar-hora", stdout=out)
        self.assertEqual(json.loads(out.getvalue())["con_novedades"], 0)


class ReclamoConNumerosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.polo = Prenda.objects.get_or_create(slug="polos", defaults={"nombre": "Polos"})[0]
        self.p = Perfil.objects.create(tipo="taller", nombre="Juan Pérez", origen="importado", whatsapp_anuncio="987111222")
        self.p.prendas.add(self.polo)
        VistaDia.objects.create(perfil=self.p, fecha=timezone.localdate(), n=11)
        alguien = Usuario.objects.create_user("955200009", "Cliente", rol="cliente")
        Contacto.objects.create(usuario=alguien, perfil=self.p)
        _pedido("polos")

    def test_numeros_y_frases(self):
        n = gancho.numeros(self.p)
        self.assertEqual((n["vistas"], n["contactos"], n["pedidos"]), (11, 1, 1))
        self.assertEqual(gancho.frases(n), ["En 30 días: 11 visitas a esta ficha",
                                            "Esta semana: 1 cliente buscaron taller de polos en ChambaTex"])
        self.assertIn("1 persona tocó su WhatsApp", gancho.frases(n, con_toques=True)[0])
        inv = gancho.texto_invitacion(self.p)
        self.assertNotIn("http", inv)  # el 1.er mensaje pide permiso, sin enlace
        self.assertIn("QUITAR", inv)

    def test_ficha_sin_dueno_muestra_numeros_y_banner_de_invitacion(self):
        publico = self.client.get(self.p.get_absolute_url()).content.decode()
        self.assertIn("visitas a esta ficha", publico)
        self.assertNotIn("tocó su WhatsApp", publico)  # al público no se le dice cuántos lo contactaron
        cache.clear()
        html = self.client.get(self.p.get_absolute_url() + "?reclamar=1").content.decode()
        self.assertIn("1 persona tocó su WhatsApp", html)
        self.assertNotIn('class="wa-fija"', html)
        self.assertIn("Esta es tu ficha en", html)
        self.assertNotIn("987111222", html)  # el celular nunca va en el HTML

    def test_admin_invitar_marca_y_abre_whatsapp(self):
        staff = Usuario.objects.create_superuser("955200010", "Equipo", password="x-clave-larga-1")
        self.client.force_login(staff)
        from django.conf import settings
        base = f"/{settings.ADMIN_RUTA}/invitar-talleres/"
        self.assertContains(self.client.get(base), "Pedir permiso por WhatsApp")
        r = self.client.post(f"{base}{self.p.pk}/")
        self.assertTrue(r["Location"].startswith("https://wa.me/51987111222?text="))
        self.assertNotIn("reclamar%3D1", r["Location"])
        self.p.refresh_from_db()
        self.assertIsNotNone(self.p.invitado_reclamo)
        self.assertNotIn(self.p, gancho.candidatos())  # no se repite por 30 días
        r = self.client.post(f"{base}{self.p.pk}/", {"paso": "enlace"})
        self.assertIn("reclamar%3D1", r["Location"])
        # respondió QUITAR: se oculta y su número no vuelve a importarse
        from cuentas.models import hash_celular
        Perfil.objects.filter(pk=self.p.pk).update(celular_huella=hash_celular("987111222"))
        self.client.post(f"{base}{self.p.pk}/", {"paso": "quitar"})
        self.p.refresh_from_db()
        self.assertFalse(self.p.activo)
        self.assertTrue(gancho.pidio_quitar(hash_celular("987111222")))
        # otra ficha suya que estaba sin número y ahora lo trae (se leyó de su foto) tampoco queda visible
        from directorio.management.commands.importar_hipertex import Command
        otra = Perfil.objects.create(tipo="taller", nombre="Taller importado", origen=Perfil.Origen.IMPORTADO, origen_ref="hipertex:x")
        self.assertEqual(Command()._una({"tipo": "taller"}, "987111222", "x", "hipertex:x", otra, {}, {}, {}, {}, {}, {}, {}, {}),
                         (None, False))
        otra.refresh_from_db()
        self.assertEqual((otra.activo, otra.whatsapp_anuncio), (False, ""))


class AvisosWhatsappTests(TestCase):
    """council 03-12-2026: permiso aparte para WhatsApp y resumen diario por plantilla."""

    def setUp(self):
        from cuentas.models import Usuario
        self.u = Usuario.objects.create_user(celular="955000777", nombre="Rosa Taller", password="x-clave-123", rol="taller")
        self.client.force_login(self.u)

    def test_activar_y_apagar_guarda_fecha(self):
        from sitio.models import Novedad
        r = self.client.post("/avisos-whatsapp/", {"accion": "si"})
        self.assertEqual(r.status_code, 302)
        self.assertIsNotNone(Novedad.objects.get(usuario=self.u).whatsapp_si)
        self.assertContains(self.client.get("/para-ti/"), "Apagar avisos por WhatsApp")
        self.client.post("/avisos-whatsapp/", {"accion": "no"})
        self.assertIsNone(Novedad.objects.get(usuario=self.u).whatsapp_si)

    def test_panel_no_muestra_el_celular_completo(self):
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Avísame por WhatsApp")
        self.assertContains(r, "terminado en 777")
        self.assertNotContains(r, "955000777")
        self.assertNotContains(r, "council 03-12-2026")  # ningún comentario de plantilla a la vista

    def test_get_no_cambia_nada(self):
        self.assertEqual(self.client.get("/avisos-whatsapp/").status_code, 405)

    def test_envio_por_plantilla_una_vez_al_dia(self):
        import io
        from unittest import mock
        from django.core.management import call_command
        from sitio.models import Novedad
        Novedad.objects.create(usuario=self.u, whatsapp_si=timezone.now())
        with mock.patch("sitio.whatsapp.listo", return_value=True), \
             mock.patch("sitio.whatsapp.enviar_plantilla", return_value=True) as enviar, \
             mock.patch("sitio.novedades.secciones", return_value=[{"n": 2, "items": [], "con_filtro": True}]):
            call_command("novedades", "enviar", "--forzar-hora", stdout=io.StringIO())
            call_command("novedades", "enviar", "--forzar-hora", stdout=io.StringIO())
        self.assertEqual(enviar.call_count, 1)
        self.assertEqual(enviar.call_args[0][0], "955000777")
        self.assertIsNotNone(Novedad.objects.get(usuario=self.u).whatsapp_avisado)
