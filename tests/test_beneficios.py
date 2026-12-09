from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from avisos import servicios
from avisos.models import Aviso, PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Contacto, Perfil, Zona
from sitio.beneficios import otorgar_bienvenida
from sitio.models import Beneficio, Invitacion

CLAVE = "Costura2026"


class BeneficiosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.zona, _ = Zona.objects.get_or_create(nombre="Gamarra", slug="gamarra")

    def usuario(self, cel, rol="taller", verificado=False, **kw):
        return Usuario.objects.create_user(cel, f"U {cel}", password=CLAVE, rol=rol,
                                           celular_verificado=verificado, **kw)

    def perfil(self, u, tipo="taller"):
        return Perfil.objects.create(tipo=tipo, nombre=f"Perfil {u.celular}", dueno=u, descripcion="Confecciono polos")

    def test_bienvenida_de_taller_da_cinco_clientes_y_destacado(self):
        u = self.usuario("961000001", ofertas_pendientes=True)
        perfil = self.perfil(u)
        u.celular_verificado = True
        u.save()
        self.assertEqual(Beneficio.disponibles(u, Beneficio.Tipo.CONTACTOS), 5)
        self.assertEqual(Beneficio.disponibles(u, Beneficio.Tipo.DESTACADO), 7)
        perfil.refresh_from_db()
        self.assertGreater(perfil.destacado_hasta, timezone.now())
        u.refresh_from_db()
        self.assertFalse(u.ofertas_pendientes)
        u.celular_verificado = True
        u.save()
        self.assertEqual(Beneficio.objects.filter(usuario=u, origen=Beneficio.Origen.BIENVENIDA).count(), 2)

    def test_bienvenida_de_maquinista_da_cinco_postulaciones(self):
        u = self.usuario("961000002", rol="maquinista", ofertas_pendientes=True)
        u.celular_verificado = True
        u.save()
        self.assertEqual(Beneficio.disponibles(u, Beneficio.Tipo.POSTULACIONES), 5)
        self.assertEqual(Beneficio.disponibles(u, Beneficio.Tipo.CONTACTOS), 0)

    def test_usuarios_antiguos_no_reciben_bienvenida(self):
        u = self.usuario("961000003", verificado=True)
        self.assertFalse(otorgar_bienvenida(u))
        self.assertFalse(Beneficio.objects.filter(usuario=u).exists())

    def test_registro_guarda_ref_y_al_verificar_gana_el_invitador(self):
        invitador = self.usuario("961000010", verificado=True)
        self.perfil(invitador)
        invitacion = Invitacion.crear(invitador)
        r = self.client.post(reverse("cuentas:registro") + f"?ref={invitacion.codigo}",
                             {"celular": "961000011", "clave": CLAVE, "acepto": "on"})
        self.assertEqual(r.status_code, 302)
        self.client.post(r["Location"], {"nombre": "Invitado", "rol": "taller"})
        invitado = Usuario.objects.get(celular="961000011")
        self.assertEqual(invitado.invitado_por_id, invitador.pk)
        self.assertTrue(invitado.ofertas_pendientes)
        invitado.celular_verificado = True
        invitado.save()
        invitacion.refresh_from_db()
        self.assertEqual(invitacion.usado_por_id, invitado.pk)
        self.assertEqual(Beneficio.disponibles(invitador, Beneficio.Tipo.CONTACTOS), 3)
        self.assertEqual(Beneficio.disponibles(invitado, Beneficio.Tipo.CONTACTOS), 5)

    def test_tres_invitados_verificados_dan_diez_avisos_y_destacado(self):
        invitador = self.usuario("961000020", verificado=True)
        perfil = self.perfil(invitador)
        for i in range(3):
            invitado = self.usuario(f"96100002{i + 1}", invitado_por=invitador)
            invitado.celular_verificado = True
            invitado.save()
        self.assertEqual(Beneficio.disponibles(invitador, Beneficio.Tipo.AVISOS), 10)
        perfil.refresh_from_db()
        self.assertGreater(perfil.destacado_hasta, timezone.now())
        self.assertEqual(Beneficio.disponibles(invitador, Beneficio.Tipo.CONTACTOS), 9)

    def test_cupo_de_avisos_gasta_oferta_antes_del_gratis(self):
        u = self.usuario("961000030", verificado=True)
        Beneficio.otorgar(u, Beneficio.Tipo.AVISOS, 1, 7)
        self.assertIn("avisos de tus ofertas", servicios.cupo(u).texto)
        aviso = servicios.publicar(u, tipo=Aviso.Tipo.TALLER, titulo="Busco taller", detalle="Confeccionar polos")
        self.assertIsNotNone(aviso.beneficio_id)
        self.assertIn("aviso gratis disponible", servicios.cupo(u).texto)

    def test_beneficio_de_contacto_no_gasta_el_cupo_semanal(self):
        u = self.usuario("961000040", verificado=True)
        self.perfil(u)
        Beneficio.otorgar(u, Beneficio.Tipo.CONTACTOS, 1, 7)
        zona = self.zona
        pedidos = [PedidoVisto.objects.create(ref=f"benef{i}", prendas="polos",
                                              publicado=timezone.now() - timedelta(hours=2),
                                              whatsapp="987654321", enlace="https://ejemplo.test/g", zona=zona)
                   for i in range(2)]
        self.client.force_login(u)
        self.assertTrue(self.client.post(f"/contactar/pedido/{pedidos[0].pk}/")["Location"].startswith("https://wa.me/"))
        self.assertTrue(self.client.post(f"/contactar/pedido/{pedidos[1].pk}/")["Location"].startswith("https://wa.me/"))
        primero = PedidoContacto.objects.get(pedido=pedidos[0])
        segundo = PedidoContacto.objects.get(pedido=pedidos[1])
        self.assertIsNotNone(primero.beneficio_id)
        self.assertIsNone(segundo.beneficio_id)
        self.assertFalse(segundo.gratis_sin_respuesta)

    def test_postulacion_con_beneficio_sale_destacada_y_la_ve_el_taller(self):
        dueno = self.usuario("961000050", verificado=True)
        self.perfil(dueno)
        aviso = Aviso.objects.create(autor=dueno, tipo=Aviso.Tipo.PERSONAL, titulo="Busco costurera",
                                     detalle="Remalladora", vence=timezone.now() + timedelta(days=5))
        postulante = self.usuario("961000051", rol="maquinista", verificado=True)
        Beneficio.otorgar(postulante, Beneficio.Tipo.POSTULACIONES, 1, 7)
        self.client.force_login(postulante)
        self.assertTrue(self.client.post(f"/contactar/aviso/{aviso.pk}/")["Location"].startswith("https://wa.me/"))
        contacto = Contacto.objects.get(usuario=postulante, aviso_id=aviso.pk)
        self.assertTrue(contacto.destacada)
        self.assertIsNotNone(contacto.beneficio_id)
        self.assertEqual(aviso.postulantes.count(), 1)
        self.client.force_login(dueno)
        html = self.client.get(reverse("avisos:postulantes", args=[aviso.pk])).content.decode()
        self.assertIn("Postulación destacada", html)
        self.assertNotIn(postulante.celular, html)

    def test_pagina_de_ofertas_muestra_el_enlace_y_los_creditos(self):
        u = self.usuario("961000060", verificado=True)
        Beneficio.otorgar(u, Beneficio.Tipo.CONTACTOS, 2, 7)
        self.client.force_login(u)
        html = self.client.get(reverse("cuentas:beneficios")).content.decode()
        self.assertIn('<p class="vis-num">2</p>', html)  # Percy 09-12-2026: tarjeta con número grande
        self.assertIn("clientes para escribir", html)
        self.assertIn("?ref=", html)
