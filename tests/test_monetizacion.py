"""Fugas de cobro cerradas (Percy 25-11-2026: «corrige todo»)."""
from datetime import timedelta

from django.core.cache import cache
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from avisos import servicios
from avisos.models import Aviso, PedidoContacto, PedidoVisto, Plan, Suscripcion
from chat.models import Conversacion
from cuentas.dispositivo import COOKIE, SALT
from cuentas.models import Usuario
from directorio.models import Contacto, Perfil, Zona

POST = "https://www.facebook.com/groups/123/posts/456/"


def usuario(cel, rol="taller", **kw):
    return Usuario.objects.create_user(cel, f"U {cel}", rol=rol, celular_verificado=True, **kw)


def ilimitado(u):
    plan = Plan.objects.get(codigo="ilimitado")
    return Suscripcion.objects.create(usuario=u, plan=plan, vence=timezone.now() + timedelta(days=30))


def taller(cel, rol="taller"):
    """Taller con ficha completa (requisito para escribir a clientes)."""
    u = usuario(cel, rol=rol)
    Perfil.objects.create(tipo=rol if rol in ("taller", "proveedor") else "taller", nombre=f"Taller {cel}", dueno=u,
                          descripcion="Confecciono polos")
    return u


@mock.patch.object(servicios, "LANZAMIENTO_HASTA", None)  # reglas normales; el lanzamiento se prueba aparte
class PedidosConPlanTests(TestCase):
    def setUp(self):
        cache.clear()
        self.zona, _ = Zona.objects.get_or_create(nombre="Gamarra")

    def pedido(self, n=0, horas=2):
        return PedidoVisto.objects.create(ref=f"m{n}", prendas="polos", publicado=timezone.now() - timedelta(hours=horas),
                                          whatsapp="987654321", enlace=POST, zona=self.zona)

    def abre(self, p, que=""):
        return self.client.post(f"/contactar/pedido/{p.pk}/{que}")["Location"]

    def test_sin_plan_un_cliente_gratis_por_semana(self):
        a, b = self.pedido(1), self.pedido(2)
        self.client.force_login(taller("955100001"))
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Sin plan puedes escribir a 1 cliente gratis por semana", html)
        self.assertIn(f"/avisos/pedido/{a.pk}/", html)  # la portada lleva al detalle
        self.assertIn("Gasta 1 de tus clientes de la semana", self.client.get(f"/avisos/pedido/{a.pk}/").content.decode())
        self.assertTrue(self.abre(a).startswith("https://wa.me/"))
        self.assertEqual(self.abre(b), "/avisos/planes/")
        self.assertEqual(self.abre(b, "publicacion/"), "/avisos/planes/")
        self.assertFalse(PedidoContacto.objects.filter(pedido=b).exists())
        self.assertTrue(self.abre(a).startswith("https://wa.me/"))  # al que ya le escribió puede volver
        self.assertIn("Escríbele con el plan Ilimitado", self.client.get(f"/avisos/pedido/{b.pk}/").content.decode())
        html = self.client.get("/avisos/?tipo=taller").content.decode()
        self.assertIn("Ya tomaste tu cliente gratis de esta semana", html)
        self.assertIn("tienes otro", html)

    def test_ilimitado_escribe_a_todos(self):
        u = taller("955100002")
        ilimitado(u)
        self.client.force_login(u)
        for i in range(5):
            self.assertTrue(self.abre(self.pedido(10 + i)).startswith("https://wa.me/"))

    def test_paquete_y_prueba_tienen_tope_de_3(self):
        for cel, sus in (("955100003", dict(plan=Plan.objects.get(codigo="20-avisos"), avisos_restantes=20)),
                         ("955100004", dict(plan=Plan.objects.get(codigo="ilimitado"), es_prueba=True))):
            u = taller(cel)
            Suscripcion.objects.create(usuario=u, vence=timezone.now() + timedelta(days=7), **sus)
            self.client.cookies.clear()  # otro navegador (el cupo se cuenta por navegador)
            self.client.force_login(u)
            pedidos = [self.pedido(int(cel[-2:]) * 10 + i) for i in range(4)]
            for p in pedidos[:3]:
                self.assertTrue(self.abre(p).startswith("https://wa.me/"), cel)
            self.assertEqual(self.abre(pedidos[3]), "/avisos/planes/", cel)

    def test_pago_en_revision_da_3_por_24_horas(self):
        from avisos.models import Pago
        u = taller("955100005")
        Pago.objects.create(usuario=u, plan=Plan.objects.get(codigo="ilimitado"), monto=30, captura="pagos/x.webp")
        self.assertEqual(servicios.acceso_pedidos(u).tope, 3)

    def test_sin_ficha_completa_pide_completarla(self):
        u = usuario("955100006")
        self.client.force_login(u)
        self.assertEqual(self.abre(self.pedido(30)), "/mi-ficha/")
        self.assertIn("Completa tu ficha para escribir", self.client.get("/avisos/?tipo=taller").content.decode())

    def test_otros_roles_van_a_su_lado(self):
        p = self.pedido(3)
        self.client.force_login(usuario("955200001", rol="maquinista"))
        self.assertEqual(self.abre(p), "/avisos/?tipo=personal")
        self.assertEqual(self.abre(p, "publicacion/"), "/avisos/?tipo=personal")
        self.assertIn("Ver talleres que buscan personal", self.client.get("/avisos/?tipo=taller").content.decode())
        for rol in ("cliente", "marca", "tienda"):
            self.client.cookies.clear()  # otro navegador (el cupo se cuenta por navegador)
            self.client.force_login(usuario(f"9552000{len(rol):02d}", rol=rol))
            self.assertFalse(self.abre(p).startswith("https://wa.me"))
        self.assertFalse(PedidoContacto.objects.exists())

    def test_sin_respuesta_en_48h_es_gratis_y_no_gasta_cupo(self):
        viejo, nuevo = self.pedido(40, horas=50), self.pedido(41)
        self.client.force_login(taller("955100007"))
        self.assertIn("Nadie le escribió", self.client.get(f"/avisos/pedido/{viejo.pk}/").content.decode())
        self.assertTrue(self.abre(viejo).startswith("https://wa.me/"))
        self.assertTrue(PedidoContacto.objects.get(pedido=viejo).gratis_sin_respuesta)
        self.assertTrue(self.abre(nuevo).startswith("https://wa.me/"))  # su cliente gratis sigue disponible

    def test_cupo_por_navegador(self):
        from django.core import signing
        a, b = self.pedido(50), self.pedido(51)
        primero, segundo = taller("955100008"), taller("955100009")
        PedidoContacto.objects.create(pedido=a, usuario=primero)
        self.client.force_login(segundo)
        self.client.cookies[COOKIE] = signing.get_cookie_signer(salt=COOKIE + SALT).sign(f"{segundo.pk},{primero.pk}")
        self.assertEqual(self.abre(b), "/avisos/planes/")

    def test_ver_publicacion_toma_un_cupo_del_cliente(self):
        p = self.pedido(4)
        for i in range(PedidoVisto.MAX_TALLERES):
            self.client.cookies.clear()  # otro navegador (el cupo se cuenta por navegador)
            self.client.force_login(taller(f"95530000{i}"))
            self.assertEqual(self.abre(p, "publicacion/"), POST)
        self.client.cookies.clear()
        self.client.force_login(taller("955300009"))
        self.assertNotEqual(self.abre(p, "publicacion/"), POST)

    def test_reabrir_no_gasta_el_freno_diario(self):
        from directorio.contacto import MAX_POR_DIA
        p = self.pedido(60)
        self.client.force_login(taller("955100010"))
        for _ in range(MAX_POR_DIA + 5):
            self.assertTrue(self.abre(p).startswith("https://wa.me/"))


class PausarNoSaltaCupoTests(TestCase):
    def test_reactivar_no_da_un_segundo_aviso_gratis(self):
        u = usuario("955400001")
        self.client.force_login(u)
        a = servicios.publicar(u, tipo=Aviso.Tipo.PERSONAL, titulo="Busco remalladora", detalle="Turno día")
        self.client.post(f"/avisos/{a.pk}/pausar/")
        b = servicios.publicar(u, tipo=Aviso.Tipo.PERSONAL, titulo="Busco recta", detalle="Turno noche")
        self.client.post(f"/avisos/{a.pk}/pausar/")  # intenta reactivar A
        a.refresh_from_db()
        self.assertEqual(a.estado, Aviso.Estado.PAUSADO)
        self.assertEqual(Aviso.vigentes().filter(autor=u).count(), 1)
        # si pausa B, sí puede reactivar A
        self.client.post(f"/avisos/{b.pk}/pausar/")
        self.client.post(f"/avisos/{a.pk}/pausar/")
        a.refresh_from_db()
        self.assertEqual(a.estado, Aviso.Estado.ACTIVO)

    def test_con_ilimitado_reactiva_sin_problema(self):
        u = usuario("955400002")
        a = servicios.publicar(u, tipo=Aviso.Tipo.PERSONAL, titulo="Uno", detalle="x")
        Aviso.objects.filter(pk=a.pk).update(estado=Aviso.Estado.PAUSADO)
        servicios.publicar(u, tipo=Aviso.Tipo.PERSONAL, titulo="Dos", detalle="x")
        ilimitado(u)
        a.refresh_from_db()
        self.assertTrue(servicios.puede_reactivar(u, a).puede)


class PruebaUnaPorNavegadorTests(TestCase):
    def test_otra_cuenta_del_mismo_navegador_no_trae_otra_prueba(self):
        viejo = usuario("955500001")
        Suscripcion.objects.create(usuario=viejo, plan=Plan.objects.get(codigo="ilimitado"), es_prueba=True,
                                   vence=timezone.now() - timedelta(days=1))
        nuevo = usuario("955500002")
        from django.core import signing
        from django.test import RequestFactory
        request = RequestFactory().get("/mi-ficha/")
        request.COOKIES[COOKIE] = signing.get_cookie_signer(salt=COOKIE + SALT).sign(f"{nuevo.pk},{viejo.pk}")
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller Nuevo", dueno=nuevo, descripcion="Polos")
        self.assertIsNone(servicios.iniciar_prueba(perfil, request))
        self.assertFalse(Suscripcion.objects.filter(usuario=nuevo, es_prueba=True).exists())

    def test_sin_otra_cuenta_si_hay_prueba(self):
        u = usuario("955500003")
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller Solo", dueno=u, descripcion="Polos")
        self.assertIsNotNone(servicios.iniciar_prueba(perfil, None))


class ChatCuentaComoContactoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.dueno = usuario("955600001")
        self.perfil = Perfil.objects.create(tipo="taller", nombre="Taller Chat", dueno=self.dueno, descripcion="x")
        self.marca = usuario("955600002", rol="marca")
        self.client.force_login(self.marca)

    def test_chat_nuevo_suma_en_estadisticas_y_seguirlo_no(self):
        self.client.post(f"/chat/iniciar/perfil/{self.perfil.pk}/")
        self.client.post(f"/chat/iniciar/perfil/{self.perfil.pk}/")
        self.assertEqual(Conversacion.objects.filter(tipo="directa").count(), 1)
        self.assertEqual(Contacto.objects.filter(perfil=self.perfil, usuario=self.marca).count(), 1)

    def test_chat_usa_el_mismo_freno_diario(self):
        from directorio.contacto import MAX_POR_DIA
        from sitio.limites import excede_usuario
        for _ in range(MAX_POR_DIA):
            excede_usuario(self.marca, "wa", MAX_POR_DIA, 86400)
        self.client.post(f"/chat/iniciar/perfil/{self.perfil.pk}/")
        self.assertFalse(Conversacion.objects.filter(tipo="directa").exists())


class ModoLanzamientoTests(TestCase):
    """Percy 27-11-2026: durante el lanzamiento la cuenta sin plan tiene 3 clientes por semana, y luego vuelve a 1."""
    def setUp(self):
        cache.clear()
        self.zona = Zona.objects.get_or_create(nombre="Gamarra", defaults={"slug": "gamarra-l"})[0]

    def pedido(self, n):
        return PedidoVisto.objects.create(ref=f"l{n}", prendas="polos", publicado=timezone.now() - timedelta(hours=2),
                                          whatsapp="987654321", enlace=POST, zona=self.zona)

    def test_en_lanzamiento_tres_clientes_y_texto_de_regalo(self):
        hoy = timezone.localdate()
        with mock.patch.object(servicios, "LANZAMIENTO_HASTA", hoy):
            u = taller("955300001")
            acc = servicios.acceso_pedidos(u)
            self.assertEqual((acc.tope, acc.lanzamiento), (3, hoy))
            self.client.force_login(u)
            ps = [self.pedido(i) for i in range(4)]
            self.assertIn("Por el lanzamiento te regalamos 3 clientes por semana",
                          self.client.get("/avisos/?tipo=taller").content.decode())
            for p in ps[:3]:
                self.assertTrue(self.client.post(f"/contactar/pedido/{p.pk}/")["Location"].startswith("https://wa.me/"))
            self.assertEqual(self.client.post(f"/contactar/pedido/{ps[3].pk}/")["Location"], "/avisos/planes/")
            self.assertIn("Ya tomaste tus 3 clientes de regalo de esta semana",
                          self.client.get("/avisos/?tipo=taller").content.decode())

    def test_despues_del_lanzamiento_vuelve_a_uno(self):
        with mock.patch.object(servicios, "LANZAMIENTO_HASTA", timezone.localdate() - timedelta(days=1)):
            acc = servicios.acceso_pedidos(taller("955300002"))
            self.assertEqual((acc.tope, acc.lanzamiento), (1, None))

    def test_con_plan_no_cambia(self):
        from avisos.models import Pago
        u = taller("955300003")
        Pago.objects.create(usuario=u, plan=Plan.objects.get(codigo="ilimitado"), monto=30, captura="pagos/x.webp")
        with mock.patch.object(servicios, "LANZAMIENTO_HASTA", timezone.localdate()):
            acc = servicios.acceso_pedidos(u)
            self.assertEqual((acc.tope, acc.lanzamiento), (3, None))
