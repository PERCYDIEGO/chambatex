"""Percy 14-12-2026: «en Para ti mejora los avisos que recomendamos, colócale cards»."""
from datetime import timedelta

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.models import Aviso, PedidoContacto, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Contacto, Especialidad, Perfil, Prenda, Zona
from sitio import novedades
from sitio.models import Novedad
from sitio.tarjetas import VISIBLES, _dibujo, titulo_limpio


class TituloTests(SimpleTestCase):
    def test_limpia_gritos_simbolos_y_zona_repetida(self):
        z = Zona(nombre="Gamarra")
        self.assertEqual(titulo_limpio("SE NECESITA COSTURERA CON EXPERIENCIA* (oculto) en Gamarra", z),
                         "Se necesita costurera con experiencia")
        self.assertEqual(titulo_limpio("busco taller en gamarra hoy", z), "Busco taller en Gamarra hoy")
        self.assertEqual(titulo_limpio("Necesito costureras para taller ubicado en…"), "Necesito costureras para taller ubicado…")
        self.assertEqual(titulo_limpio("Servicio de ojal y botón Wahtsapp"), "Servicio de ojal y botón")
        self.assertEqual(titulo_limpio("Hola, buenas noches grupo, busco cerradora"), "Busco cerradora")
        self.assertEqual(titulo_limpio("𝗕𝘂𝘀𝗰𝗼 taller 1️⃣ ►"), "Busco taller 1")
        self.assertEqual(titulo_limpio("✨ (oculto)"), "Aviso sin título")  # nunca queda una card sin título

    def test_dibujo_segun_lo_primero_que_nombra(self):
        self.assertEqual(_dibujo("clientes", "shorts, polos"), "short")
        self.assertEqual(_dibujo("clientes", "camisas"), "camisa")
        self.assertEqual(_dibujo("clientes", "poleras/hoodies"), "polera")
        self.assertEqual(_dibujo("clientes", "mochilas"), "recta")  # neutro
        self.assertEqual(_dibujo("ofertas", "Servicio de bordado de polos"), "bordado")
        self.assertEqual(_dibujo("chambas", "", "cortador"), "corte")


class CardsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = self._usuario("955300001", "taller")
        self.perfil = Perfil.objects.create(tipo="taller", nombre="Uno", dueno=self.u, descripcion="Hacemos polos y poleras desde 2015")
        self.perfil.prendas.add(Prenda.objects.get_or_create(slug="polos", defaults={"nombre": "Polos"})[0])
        self.client.force_login(self.u)

    def _usuario(self, celular, rol):
        u = Usuario.objects.create_user(celular, "Uno", rol=rol, celular_verificado=True)
        Usuario.objects.filter(pk=u.pk).update(creado=timezone.now() - timedelta(days=30))
        Novedad.objects.create(usuario=u, ficha_recordada=timezone.now(), vistas_en=timezone.now() - timedelta(days=6))
        return Usuario.objects.get(pk=u.pk)

    def _pedido(self, n, horas=2, **k):
        return PedidoVisto.objects.create(prendas="polos", whatsapp="987654321", ref=f"c{n}", publicado=timezone.now() - timedelta(hours=horas), **k)

    def _llenar(self, pedido, n):
        for k in range(n):
            PedidoContacto.objects.create(pedido=pedido, usuario=Usuario.objects.create_user(f"95540{pedido.pk % 100:02d}{k:02d}", "T", rol="taller"))

    def test_card_de_pedido_sin_foto_ni_numero(self):
        self._pedido(1, cantidad=3000, foto="anuncios/abc.webp")
        r = self.client.get("/para-ti/")
        self.assertContains(r, 'class="rec"')
        self.assertContains(r, "3,000 polos")
        self.assertContains(r, "Nadie de ChambaTex le escribió aún")
        self.assertNotContains(r, "abc.webp")
        self.assertNotContains(r, "987654321")

    def test_suma_pedidos_vigentes_de_ambos_origenes_y_respeta_la_prenda(self):
        grupo = self._pedido(1)
        cliente = self._usuario("955300004", "cliente")
        nativo = Aviso.objects.create(pk=grupo.pk, autor=cliente, tipo=Aviso.Tipo.TALLER,
                                      titulo="Busco taller para una producción", prenda=self.perfil.prendas.first())
        casaca = Prenda.objects.get_or_create(slug="casacas", defaults={"nombre": "Casacas"})[0]
        Aviso.objects.create(autor=cliente, tipo=Aviso.Tipo.TALLER, titulo="Solo casacas, no polos", prenda=casaca)
        Aviso.objects.create(autor=self.u, tipo=Aviso.Tipo.TALLER, titulo="Mi propio pedido de polos")
        Aviso.objects.create(autor=cliente, tipo=Aviso.Tipo.TALLER, titulo="Pedido vencido de polos",
                             vence=timezone.now() - timedelta(minutes=5))

        r = self.client.get("/para-ti/")
        s = r.context["secciones"][0]
        self.assertEqual(s["n"], 2)
        self.assertEqual({i["url"] for i in s["items"]}, {f"/avisos/{nativo.pk}/", f"/avisos/pedido/{grupo.pk}/"})
        self.assertContains(r, "Publicado en ChambaTex")
        self.assertContains(r, f'id="rec-aviso-{nativo.pk}-d"')
        self.assertContains(r, f'id="rec-pedido-{grupo.pk}-d"')

    def test_busca_pedidos_nativos_por_texto_y_marca_el_contacto_previo(self):
        cliente = self._usuario("955300004", "cliente")
        a = Aviso.objects.create(autor=cliente, tipo=Aviso.Tipo.TALLER, titulo="Busco taller", detalle="Pedido de polos")
        Contacto.objects.create(usuario=self.u, aviso_id=a.pk)

        r = self.client.get("/para-ti/")
        s = r.context["secciones"][0]
        self.assertEqual(s["n"], 0)
        self.assertEqual([i["url"] for i in s["items"]], [f"/avisos/{a.pk}/"])
        self.assertContains(r, "Ya le escribiste")
        self.assertNotContains(r, "Para pedidos de grupos:")

    def test_los_llenos_no_se_recomiendan_ni_cuentan(self):
        lleno, libre = self._pedido(1, horas=1), self._pedido(2, horas=5)
        self._llenar(lleno, PedidoVisto.MAX_TALLERES)
        self.assertEqual(novedades.contar(self.u), 1)
        html = self.client.get("/para-ti/").content.decode()
        self.assertIn(f"/avisos/pedido/{libre.pk}/", html)
        self.assertNotIn(f"/avisos/pedido/{lleno.pk}/", html)

    def test_a_quien_ya_le_escribi_se_dice(self):
        PedidoContacto.objects.create(pedido=self._pedido(1), usuario=self.u)
        self.assertEqual(novedades.contar(self.u), 0)
        self.assertContains(self.client.get("/para-ti/"), "Ya le escribiste")

    def test_sin_respuesta_en_48_h_sale_gratis_y_la_nota_lo_explica(self):
        self._pedido(1, horas=3)
        self.assertNotContains(self.client.get("/para-ti/"), "Gratis: nadie")
        self._pedido(2, horas=50)
        r = self.client.get("/para-ti/")  # segunda visita: sin nuevos, pero la nota del cupo sigue
        self.assertContains(r, "Gratis: nadie", count=1)
        self.assertContains(r, "No hay pedidos nuevos")
        self.assertContains(r, "no gastan ninguno")

    def test_al_volver_a_entrar_las_chambas_siguen_ahi(self):
        m = self._usuario("955300003", "maquinista")
        Perfil.objects.create(tipo="maquinista", nombre="Ana", dueno=m,
                              especialidad=Especialidad.objects.get_or_create(slug="rectista", defaults={"nombre": "Rectista"})[0])
        t = Perfil.objects.create(tipo="taller", nombre="T", dueno=self.u)
        Aviso.objects.create(tipo="personal", titulo="Busco rectista", detalle="Para polos", perfil=t, autor=self.u,
                             creado=timezone.now() - timedelta(hours=3), vence=timezone.now() + timedelta(days=5))
        self.client.force_login(m)
        self.assertContains(self.client.get("/para-ti/"), 'class="rec"')
        r = self.client.get("/para-ti/")
        self.assertContains(r, 'class="rec"')
        self.assertContains(r, "No hay chambas nuevas de tu oficio desde tu última visita")
        self.assertEqual(novedades.contar(m), 0)

    def test_primeras_visibles_y_el_resto_plegado(self):
        for n in range(VISIBLES + 3):
            self._pedido(n, horas=n + 1)
        self.assertContains(self.client.get("/para-ti/"), "Ver 3 más")

    def test_las_consultas_no_crecen_con_los_avisos(self):
        m = self._usuario("955300002", "maquinista")
        rec = Especialidad.objects.get_or_create(slug="rectista", defaults={"nombre": "Rectista"})[0]
        Perfil.objects.create(tipo="maquinista", nombre="Ana", dueno=m, especialidad=rec)
        self.client.force_login(m)

        def publicar(desde, hasta):
            for n in range(desde, hasta):
                t = Perfil.objects.create(tipo="taller", nombre=f"T{n}", dueno=self.u if n == 0 else None)
                Aviso.objects.create(tipo="personal", titulo=f"Busco rectista {n}", detalle=f"Para polos número {n}", perfil=t,
                                     autor=self.u, vence=timezone.now() + timedelta(days=5))

        def consultas():
            from django.db import connection
            from django.test.utils import CaptureQueriesContext
            from sitio import tarjetas
            p = novedades.perfil_de(m)
            with CaptureQueriesContext(connection, ) as c:
                s = tarjetas.vestir(novedades.secciones(m, timezone.now() - timedelta(days=6)), p)
            return len(c), s[0]
        publicar(0, 2)
        consultas()
        pocas, _ = consultas()
        publicar(2, 14)
        muchas, s = consultas()
        self.assertEqual(len(s["items"]), 14)
        self.assertEqual(s["items"][0]["card"]["datos"], [])  # «Rectista» ya lo dice el título de la sección
        self.assertEqual(pocas, muchas)
