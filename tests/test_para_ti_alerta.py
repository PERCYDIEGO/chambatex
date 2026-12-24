"""Percy 14-12-2026: «Para ti» recomienda lo que de verdad sirve, y plan «Alerta al toque» (S/ 5) con lista de difusión."""
import io
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from avisos import alertas, servicios
from avisos.models import Aviso, Pago, PedidoVisto, Plan, Suscripcion
from cuentas.models import Usuario
from directorio.models import Especialidad, Perfil, Prenda, Zona
from sitio import novedades, recomendar
from sitio.models import Configuracion, Novedad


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
            ("Costureras con experiencia en remalladora", {"remalladora"}),
            ("Costureros (as) remalladores", {"remalladora"}),
            ("Busco remayadora", {"remalladora"}),
            ("Calle recta 120 busco planchador", {"planchador"}),
            ("Ayudante de estampado", set()),
            ("Se necesita maquinistas con experiencia en polos", set()),
        ]:
            self.assertEqual(recomendar.oficios_de_texto(texto), esperado, texto)

    def test_lo_que_no_es_servicio(self):
        for t in ("En venta recta comodo 550 soles", "SE VENDE MÁQUINA BORDADORA", "BUSCO EMPLEO DE MEDIO TIEMPO",
                  "Máquina de coser Singer 316", "Algún taller libre en Gamarra para camisas"):
            self.assertFalse(recomendar.es_servicio(mock.Mock(titulo=t)), t)
        for t in ("Realizo servicio de ojal y botón", "Técnico en bordadoras computarizadas", "Taller disponible en santa Anita",
                  "Servicio de costura con máquina recta y remalladora", "Taller con máquinas industriales ofrece servicio",
                  "Mantenimiento de máquinas de coser", "Servicio de bordado, se busca clientes"):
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
        Perfil.objects.filter(pk=self.perfil.pk).update(latitud=-11.94, longitud=-77.06)
        self.aviso("Remalladora lejos", self.ves, 1)
        self.aviso("Remalladora cerca", self.olivos, 3)
        self.aviso("Remalladora en su zona", self.comas, 5)
        self.assertEqual(self.titulos(), ["Remalladora en su zona", "Remalladora cerca", "Remalladora lejos"])
        self.client.force_login(self.m)
        self.assertContains(self.client.get("/para-ti/"), 'Comas</span> <b class="rec-cerca">Tu zona</b>')

    def test_sin_gps_ordena_por_fecha_y_muestra_avisos_lejanos(self):
        self.aviso("Remalladora lejos", self.ves, 1)
        en_su_zona = [f"Remalladora en Comas {n}" for n in range(7)]
        for horas, titulo in enumerate(en_su_zona, start=2):
            self.aviso(titulo, self.comas, horas)
        self.assertEqual(self.titulos(), ["Remalladora lejos", *en_su_zona])
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Remalladora lejos")
        self.assertNotContains(r, "Tu zona")
        self.assertNotContains(r, "Cerca de ti")

    def test_los_generales_se_ven_al_final_y_no_cuentan(self):
        self.aviso("Se necesita maquinistas con experiencia", self.comas, 1)
        self.aviso("Busco remalladora", self.ves, 5)
        self.aviso("Busco cortador", self.comas, 1)
        s = novedades.secciones(self.m)[0]
        self.assertEqual([i["titulo"] for i in s["items"]], ["Busco remalladora", "Se necesita maquinistas con experiencia"])
        self.assertEqual(s["n"], 1)
        self.assertEqual(len(alertas.chambas_de("Remalladora", timezone.now() - timedelta(days=1))), 1)  # lo pagado: solo su oficio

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

    def test_la_segunda_visita_no_sale_vacia(self):
        self.aviso("Busco remalladora")
        self.client.force_login(self.m)
        self.client.get("/para-ti/")
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Busco remalladora")
        self.assertContains(r, "Estas son las de la semana")
        self.assertEqual(novedades.secciones(self.m)[0]["n"], 0)  # la campanita no las vuelve a contar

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
        self.client.post("/para-ti/lo-mio/", {"op": [self.recta.pk, self.remalle.pk], "principal": self.recta.pk})
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.especialidad, self.recta)
        self.client.post("/para-ti/lo-mio/", {"op": [self.remalle.pk]})
        self.assertContains(self.client.post("/para-ti/lo-mio/", {}, follow=True), "Marca al menos una opción.")
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.especialidad, self.remalle)

    def test_pide_cuenta_y_post(self):
        self.assertEqual(self.client.post("/para-ti/lo-mio/").status_code, 302)
        self.client.force_login(self.m)
        self.assertEqual(self.client.get("/para-ti/lo-mio/").status_code, 405)


class SinMostrarTodoTests(Base):
    """Percy 14-12-2026: «el para ti que te muestra parece que te muestra todo»."""

    def servicio(self, titulo, zona=None, detalle=""):
        return Aviso.objects.create(tipo="servicio", titulo=titulo, detalle=detalle or titulo, zona=zona, perfil=self.taller(titulo), vence=timezone.now() + timedelta(days=7))

    def cliente(self, rol="cliente"):
        u = Usuario.objects.create_user("955300077", "Carla", rol=rol)
        self.client.force_login(u)
        return u

    def items(self, u):
        return [i["titulo"] for i in novedades.secciones(u, timezone.now() - timedelta(days=1))[0]["items"]]

    def test_servicios_de_texto(self):
        C = recomendar.CONFECCION
        for t, e in [("Realizo servicio de ojal y botón", {"ojal-y-boton"}), ("DTF TEXTIL POR METRO", {"estampado"}),
                     ("Hola tengo taller en el 7 de mares", {C}), ("TALLER DE CORTE DISPONIBLE en Gamarra", {"corte"}),
                     ("Técnico en bordadoras computarizadas", {"tecnico-de-maquinas"}), ("Ofrezco servicio textil", set()),
                     ("Se realiza servicio de planchado de bolsillos de pretinas", {"planchado-y-acabado"}),
                     ("Sublimacion y corte laser", {"estampado"}),
                     ("Técnico en remalladoras y recubridoras", {"tecnico-de-maquinas"}),
                     ("Mantenimiento de máquinas rectas, remalladoras y botoneras", {"tecnico-de-maquinas"}),
                     ("Servicio de remalle y mantenimiento", {"remalle-y-recubierto", "tecnico-de-maquinas"}),
                     ("Taller de confección de polos, buenos acabados", {C})]:
            self.assertEqual(recomendar.servicios_de_texto(t), e, t)

    def test_cliente_sin_decir_nada_ve_tres_ejemplos_y_la_pregunta(self):
        u = self.cliente()
        for n in range(8):
            self.servicio(f"Servicio de bordado {n}")
        self.assertEqual(len(self.items(u)), 3)
        self.assertEqual(novedades.secciones(u, timezone.now() - timedelta(days=1))[0]["n"], 0)  # ni campanita ni aviso al celular
        r = self.client.get("/para-ti/")
        self.assertContains(r, "¿Qué buscas?")
        self.assertContains(r, "Por ahora, 3 ejemplos")

    def test_cliente_marca_lo_que_busca_y_sale_solo_eso(self):
        from directorio.models import Servicio
        bordado = _cat(Servicio, "bordado", "Bordado")
        u = self.cliente("marca")
        for t in ("Servicio de bordado", "Servicio de corte", "Técnico en bordadoras", "Tengo taller libre"):
            self.servicio(t)
        r = self.client.post("/para-ti/lo-mio/", {"op": [bordado.pk, "x"], "zona": self.comas.pk}, follow=True)
        self.assertContains(r, "Quién ofrece bordado")
        self.assertContains(r, "Cambiar lo que busco")
        self.assertEqual(self.items(u), ["Servicio de bordado"])
        self.assertIsNone(novedades.gustos_de(u).zona)
        self.assertNotIn("zona", Novedad.objects.get(usuario=u).gustos)
        self.assertNotContains(r, "¿En qué zona?")
        self.assertContains(r, "/proveedores/?servicio=bordado")
        self.servicio("Servicio de bordado", self.comas)  # mismo título en otra zona: es otro taller
        s = novedades.secciones(u, timezone.now() - timedelta(days=1))[0]["items"]
        self.assertEqual([i["cerca"] for i in s], [0, 0])
        Usuario.objects.filter(pk=u.pk).update(rol="cliente")  # cambió de rol: se vuelve a preguntar
        u.refresh_from_db()
        self.assertEqual(novedades.gustos_de(u).servicios, [])
        r = self.client.post("/para-ti/lo-mio/", {"op": [bordado.pk], "zona": self.comas.pk}, follow=True)
        self.assertIsNone(novedades.gustos_de(u).zona)
        self.assertNotIn("zona", Novedad.objects.get(usuario=u).gustos)
        self.assertNotContains(r, "¿En qué zona?")

    def test_cliente_que_solo_marca_prendas_ve_talleres_de_esas_prendas(self):
        polos = _cat(Prenda, "polos", "Polos")
        _cat(Prenda, "jeans", "Jeans")
        u = self.cliente()
        for t in ("Taller libre para jeans", "Taller libre para polos", "Servicio de bordado", "Taller disponible"):
            self.servicio(t)
        self.client.post("/para-ti/lo-mio/", {"prenda": [polos.pk]})
        self.servicio("Taller disponible")  # importado dos veces
        self.assertEqual(self.items(u), ["Taller libre para polos", "Taller disponible"])
        self.assertContains(self.client.get("/para-ti/"), "No dice qué prendas hace")

    def test_taller_con_ficha_de_tienda_tambien_puede_decirlo(self):
        polos = _cat(Prenda, "polos", "Polos")
        u = self.cliente("taller")
        ficha = Perfil.objects.create(tipo="tienda", nombre="T", dueno=u, zona=self.comas)
        self.assertIsNone(novedades.gustos_de(u).zona)
        for i, pr in enumerate(("polos", "casacas", "shorts", "jeans", "blusas")):
            PedidoVisto.objects.create(prendas=pr, whatsapp="987654321", publicado=timezone.now(), ref=f"y{i}")
        self.assertEqual(len(self.items(u)), 3)
        self.assertContains(self.client.get("/para-ti/"), "¿Qué prendas haces?")
        self.client.post("/para-ti/lo-mio/", {"op": [polos.pk]})
        self.assertEqual(self.items(u), ["Busca taller para polos"])
        self.assertEqual(ficha.prendas.count(), 0)  # no toca la ficha de la tienda
        self.assertIsNone(novedades.gustos_de(u).zona)
        Perfil.objects.filter(pk=ficha.pk).update(latitud=-11.94, longitud=-77.06)
        self.assertEqual(novedades.gustos_de(u).zona, self.comas)

    def test_al_proveedor_con_servicio_no_se_le_pregunta_que_confecciona(self):
        from directorio.models import Servicio
        u = self.cliente("proveedor")
        p = Perfil.objects.create(tipo="proveedor", nombre="Bordados", dueno=u)
        self.assertContains(self.client.get("/para-ti/"), "¿Para qué prendas trabajas?")
        p.servicios.add(_cat(Servicio, "bordado", "Bordado"))
        r = self.client.get("/para-ti/")
        self.assertNotContains(r, "confeccionas")
        self.assertContains(r, '<span class="lo-mio-si">Bordado</span>')

    def test_con_suficientes_cerca_no_mezcla_lo_lejano(self):
        Perfil.objects.filter(pk=self.perfil.pk).update(latitud=-11.94, longitud=-77.06)
        for n in range(6):
            self.aviso(f"Busco remalladora {n}", self.comas, perfil=self.taller(10 + n))
        self.aviso("Busco remalladora lejos", self.ves)
        self.aviso("Se necesita maquinistas")
        self.assertEqual(len(self.titulos()), 6)
        self.assertNotIn("Busco remalladora lejos", self.titulos())


class UbicacionMiFichaTests(Base):
    def test_guardar_sin_coordenadas_borra_la_ubicacion(self):
        Perfil.objects.filter(pk=self.perfil.pk).update(latitud=-11.94, longitud=-77.06)
        self.client.force_login(self.m)
        url = reverse("directorio:mi_ficha")
        boton = '<button type="button" class="btn btn-ghost" data-gps-quitar'
        self.assertContains(self.client.get(url), boton + ">")

        r = self.client.post(url, {
            "nombre": self.perfil.nombre, "zona": self.comas.pk, "especialidad": self.remalle.pk,
            "direccion": "Calle Los Álamos 123", "latitud": "", "longitud": "",
        })
        self.assertRedirects(r, self.perfil.get_absolute_url(), fetch_redirect_response=False)
        self.perfil.refresh_from_db()
        self.assertIsNone(self.perfil.latitud)
        self.assertIsNone(self.perfil.longitud)
        self.assertContains(self.client.get(url), boton + " hidden>")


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

    def test_el_numero_prende_y_apaga_el_plan(self):
        self.assertFalse(self.plan.activo)  # así la web anterior no lo vende mientras se publica la nueva
        for numero, activo in (("999888777", True), ("", False)):
            self.abrir(numero)
            self.plan.refresh_from_db()
            self.assertEqual(self.plan.activo, activo)

    def test_sin_numero_no_se_vende_solo_se_anota(self):
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Anótame")
        self.assertNotContains(r, "/avisos/planes/alerta-al-toque/pagar/")
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")
        r = self.client.get("/avisos/planes/")  # council 14-12-2026: se anuncia, sin botón de pago
        self.assertContains(r, "Muy pronto")
        self.assertNotContains(r, "alerta-al-toque/pagar/")
        self.assertContains(self.client.get("/para-ti/"), "S/ 5.00 al mes · Muy pronto")
        self.client.force_login(Usuario.objects.create_user("955777001", "Cliente Uno", rol="cliente"))
        self.assertNotContains(self.client.get("/avisos/planes/"), "Alerta al toque")
        self.client.logout()
        self.assertContains(self.client.get("/avisos/planes/"), "¿Eres maquinista?")

    def test_casillas_en_grupos_sin_perder_ninguna(self):
        from directorio.models import Especialidad, Prenda, Servicio
        from sitio.vistas_novedades import GRUPOS_LO_MIO, agrupar
        for modelo in (Servicio, Especialidad, Prenda):
            ops = [{"pk": o.pk, "slug": o.slug, "nombre": o.nombre, "si": False} for o in modelo.objects.filter(activo=True)]
            g = agrupar(modelo.__name__, ops + [{"pk": 0, "slug": "nuevo", "nombre": "Nuevo", "si": True}], "op")
            vistas = [o["slug"] for x in g["ver"] + g["mas"] for o in x["opciones"]]
            self.assertEqual(sorted(vistas), sorted([o["slug"] for o in ops] + ["nuevo"]))
            self.assertEqual([x["titulo"] for x in g["mas"]][-1], "Otros")
            self.assertEqual(g["mas"][-1]["opciones"][0]["slug"], "nuevo")  # todo lo de hoy tiene grupo
            self.assertEqual(len(g["mas"][-1]["opciones"]), 1, GRUPOS_LO_MIO[modelo.__name__])

    def test_con_numero_se_vende_solo_al_maquinista_con_oficio(self):
        self.abrir()
        self.client.force_login(self.m)
        r = self.client.get("/para-ti/")
        self.assertNotContains(r, "Activar por")  # de su oficio no salió nada esta semana: no se cobra
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")
        self.aviso("Busco remalladora")
        r = self.client.get("/para-ti/")
        self.assertContains(r, "Activar por S/ 5.00")
        self.assertContains(r, "Tienes que guardar nuestro número")
        r = self.client.get("/avisos/planes/alerta-al-toque/pagar/")
        self.assertContains(r, "las chambas de Remalladora")
        self.assertContains(r, "Guarda nuestro número")
        self.assertNotContains(r, "0 avisos")
        Usuario.objects.filter(pk=self.m.pk).update(celular_verificado=False)
        self.assertIn("verificar", self.client.get("/avisos/planes/alerta-al-toque/pagar/")["Location"])
        Usuario.objects.filter(pk=self.m.pk).update(celular_verificado=True)
        self.assertContains(self.client.get("/avisos/planes/"), "Alerta al toque")
        Perfil.objects.filter(pk=self.perfil.pk).update(especialidad=None)
        self.assertRedirects(self.client.get("/avisos/planes/alerta-al-toque/pagar/"), "/para-ti/")
        t = Usuario.objects.create_user("955300009", "Taller", rol="taller", celular_verificado=True)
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
        self.assertIn("+51999888777", self.client.get("/para-ti/chambatex.vcf").content.decode())
        self.aviso("Busco remalladora")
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
        self.assertIn("Agregar a su lista: 1", cabecera)
        self.assertIn("Busco remalladora en taller (Comas)", lista)
        self.assertNotIn("rectista", lista)
        self.assertNotIn("955300001", cabecera + lista)

    def test_admin_dice_la_lista(self):
        from django.conf import settings
        self.pagar()
        self.client.force_login(Usuario.objects.create_superuser("955300010", "Equipo", password="x-clave-larga-1"))
        r = self.client.get(f"/{settings.ADMIN_RUTA}/avisos/suscripcion/?plan__codigo=alerta-al-toque")
        self.assertContains(r, "AGREGAR a Remalladora · 955300001")

    def accion(self, nombre, *subs):
        from django.conf import settings
        self.client.force_login(Usuario.objects.filter(is_superuser=True).first()
                                or Usuario.objects.create_superuser("955300010", "Equipo", password="x-clave-larga-1"))
        self.client.post(f"/{settings.ADMIN_RUTA}/avisos/suscripcion/", {"action": nombre, "_selected_action": [s.pk for s in subs]})

    def test_listas_agregar_cambiar_renovar_baja_y_sacar(self):
        s1 = self.pagar()
        self.assertEqual(alertas.tareas()["agregar"], 1)
        self.accion("ya_agregado", s1)
        self.assertEqual(alertas.tareas()["agregar"], 0)
        # renovó: hereda la lista, y cuando vence el plan viejo NADIE dice que lo saquen
        s2 = self.pagar()
        self.assertEqual(s2.lista, "Remalladora")
        Suscripcion.objects.filter(pk=s1.pk).update(vence=timezone.now() - timedelta(days=1))
        self.assertEqual({k: v for k, v in alertas.tareas().items() if v}, {})
        # cambió de oficio principal
        Perfil.objects.filter(pk=self.perfil.pk).update(especialidad=self.recta)
        self.assertEqual(alertas.tareas()["cambiar"], 1)
        # dejó de ser maquinista: se avisa, no se esconde
        Usuario.objects.filter(pk=self.m.pk).update(rol="taller")
        self.assertEqual(alertas.tareas()["revisar"], 1)
        Usuario.objects.filter(pk=self.m.pk).update(rol="maquinista")
        self.accion("pidio_baja", s2)
        self.assertEqual(alertas.tareas()["sacar"], 1)
        self.assertEqual(alertas.resumen(timezone.now() - timedelta(days=1)), {})
        self.accion("ya_sacado", s2)
        self.assertEqual(alertas.tareas()["sacar"], 0)

    def test_pago_rechazado_se_ve_en_para_ti(self):
        self.abrir()
        p = Pago.objects.create(usuario=self.m, plan=self.plan, monto=5, captura="pagos/x.webp")
        servicios.rechazar_pago(p)
        self.client.force_login(self.m)
        self.assertContains(self.client.get("/para-ti/"), "no pagues otra vez")

    def test_si_telegram_falla_el_comando_falla_y_reintenta(self):
        import tempfile
        from pathlib import Path

        from django.core.management.base import CommandError
        self.pagar()
        with tempfile.TemporaryDirectory() as d, self.settings(BASE_DIR=Path(d)), \
                mock.patch("sitio.notificaciones.avisar_telegram", return_value=False):
            with self.assertRaises(CommandError):
                call_command("resumen_alertas", "--forzar", stdout=io.StringIO())
            self.assertFalse((Path(d) / "datos" / "resumen_alertas.txt").exists())
