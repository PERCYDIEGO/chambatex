from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from unittest.mock import patch

from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone, translation

from chat import grupo, servicios
from chat.models import Mensaje, Participante, Propuesta
from chat.templatetags.chat_extras import fecha_bandeja
from cuentas.models import Usuario
from directorio.models import Perfil, Verificacion, Zona


class BandejaChatTests(TestCase):
    @staticmethod
    def usuario(numero, nombre="Persona de prueba", rol=Usuario.Rol.CLIENTE):
        return Usuario.objects.create_user(f"900000{numero:03d}", nombre, rol=rol, celular_verificado=True)

    @classmethod
    def setUpTestData(cls):
        cls.yo = cls.usuario(0, "Dueña de prueba", Usuario.Rol.TALLER)

    def setUp(self):
        self.client.force_login(self.yo)
        self.url = reverse("chat:bandeja")

    def conversacion(self, otro, *, sin_leer=False, perfil=None, creado=None):
        conv, _, _ = servicios.obtener_o_crear_directa(self.yo, otro, perfil=perfil)
        Mensaje.objects.create(conversacion=conv, autor=otro if sin_leer else self.yo,
                               texto="Un mensaje de prueba", creado=creado or timezone.now())
        return conv

    @staticmethod
    def propuesta(conv, autor, estado=Propuesta.Estado.PENDIENTE, total=None):
        return Propuesta.objects.create(conversacion=conv, autor=autor, que="Trabajo de prueba", estado=estado, total=total)

    def test_filtros_conteos_y_grupo(self):
        otro, propone, espera, acepto = [self.usuario(i) for i in range(1, 5)]
        nueva = self.conversacion(otro, sin_leer=True)
        recibida = self.conversacion(propone)
        propia = self.conversacion(espera)
        cerrada = self.conversacion(acepto)
        Mensaje.objects.create(conversacion=nueva, autor=otro, texto="Segundo mensaje sin leer")
        self.propuesta(recibida, propone, Propuesta.Estado.ACEPTADA)
        self.propuesta(recibida, propone)
        self.propuesta(propia, self.yo)
        self.propuesta(cerrada, acepto, Propuesta.Estado.ACEPTADA)
        self.propuesta(cerrada, acepto, Propuesta.Estado.RECHAZADA)
        conv_grupo = grupo.el_grupo()
        miembro = Participante.objects.create(conversacion=conv_grupo, usuario=self.yo,
                                              ultimo_leido=timezone.now() - timedelta(days=1))
        Mensaje.objects.create(conversacion=conv_grupo, autor=otro, texto="Mensaje del grupo")

        casos = (
            ("todos", "todos", (nueva, recibida, propia, cerrada), True),
            ("sin_leer", "sin_leer", (nueva,), True),
            ("responder", "responder", (recibida,), False),
            ("cerrados", "cerrados", (cerrada,), False),
            ("desconocido", "todos", (nueva, recibida, propia, cerrada), True),
        )
        for ver, filtro, esperadas, muestra_grupo in casos:
            with self.subTest(ver=ver):
                respuesta = self.client.get(self.url, {"ver": ver})
                self.assertCountEqual(respuesta.context["conversaciones"], esperadas)
                self.assertEqual(respuesta.context["filtro"], filtro)
                self.assertEqual(bool(respuesta.context["grupo"]), muestra_grupo)
                if muestra_grupo:
                    self.assertTrue(respuesta.context["tarjetas"][0]["es_grupo"])
                    self.assertContains(respuesta, "ph-users-three")
                for texto in ("Todos 5", "Sin leer 2", "Por responder 1", "Tratos cerrados 1"):
                    self.assertContains(respuesta, texto)
                enlace = self.url if filtro == "todos" else f"?ver={filtro}"
                self.assertContains(respuesta, f'href="{enlace}" aria-current="page"')

        miembro.ultimo_leido = timezone.now()
        miembro.save(update_fields=["ultimo_leido"])
        respuesta = self.client.get(self.url, {"ver": "sin_leer"})
        self.assertIsNone(respuesta.context["grupo"])
        self.assertContains(respuesta, "Sin leer 1")
        self.assertIsNotNone(self.client.get(self.url).context["grupo"])

    def test_filtro_vacio_muestra_el_chip_activo_y_ver_todos(self):
        respuesta = self.client.get(self.url, {"ver": "responder"})
        self.assertContains(respuesta, "Todos 0")
        self.assertContains(respuesta, 'href="?ver=responder" aria-current="page">Por responder 0')
        self.assertNotContains(respuesta, 'href="?ver=sin_leer"')
        self.assertNotContains(respuesta, 'href="?ver=cerrados"')
        self.assertContains(respuesta, "No hay conversaciones para este filtro.")
        self.assertContains(respuesta, f'href="{self.url}">Ver todos</a>')
        self.assertContains(self.client.get(self.url), "Aún no tienes conversaciones.")

    def test_etiquetas_de_propuesta_con_y_sin_total(self):
        propone, sin_total, espera, acepto = [self.usuario(i) for i in range(1, 5)]
        con_importe = self.conversacion(propone)
        self.propuesta(con_importe, propone, total=Decimal("2550.00"))
        self.propuesta(self.conversacion(sin_total), sin_total)
        pendiente_mia = self.conversacion(espera)
        self.propuesta(pendiente_mia, espera, Propuesta.Estado.ACEPTADA)
        self.propuesta(pendiente_mia, self.yo)
        self.propuesta(self.conversacion(acepto), acepto, Propuesta.Estado.ACEPTADA)

        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Te propuso S/ 2,550.00", count=1)
        self.assertContains(respuesta, "Te envió una propuesta", count=1)
        self.assertContains(respuesta, "Esperando su respuesta", count=1)
        self.assertContains(respuesta, ">Trato cerrado</span>", count=1)

    def test_elige_la_ficha_activa_de_la_otra_persona(self):
        otra = self.usuario(1, "Marisol ApellidoDePrueba", Usuario.Rol.MAQUINISTA)
        sin_ficha = self.usuario(2, "Rosa ApellidoDePrueba", Usuario.Rol.MAQUINISTA)
        zona_propia = Zona.objects.create(nombre="Zona propia de prueba")
        zona_otra = Zona.objects.create(nombre="Zona de la otra persona")
        mia = Perfil.objects.create(tipo="taller", nombre="Ficha propia", dueno=self.yo, zona=zona_propia)
        Perfil.objects.create(tipo="maquinista", nombre="Ficha inactiva", dueno=otra, activo=False)
        ficha = Perfil.objects.create(tipo="maquinista", nombre=otra.nombre, dueno=otra, zona=zona_otra,
                                      avatar="avatares/ficha-de-prueba.webp")
        Verificacion.objects.create(perfil=ficha, estado=Verificacion.Estado.APROBADA,
                                    vence=timezone.now() + timedelta(days=1))
        Perfil.objects.create(tipo="maquinista", nombre="Ficha oculta", dueno=sin_ficha, activo=False)
        con_ficha = self.conversacion(otra, perfil=mia)
        sin_ficha_activa = self.conversacion(sin_ficha, perfil=mia)

        respuesta = self.client.get(self.url)
        filas = {c.pk: c for c in respuesta.context["conversaciones"]}
        self.assertEqual(filas[con_ficha.pk].ficha, ficha)
        self.assertIsNone(filas[sin_ficha_activa.pk].ficha)
        self.assertContains(respuesta, "Maquinista · Zona de la otra persona")
        self.assertContains(respuesta, 'alt="Marisol"')
        self.assertContains(respuesta, 'aria-label="Verificado"')
        self.assertContains(respuesta, 'class="av chat-avatar-denim" aria-hidden="true">R</span>')
        for texto in ("Zona propia de prueba", "Ficha inactiva", "ApellidoDePrueba", otra.celular, sin_ficha.celular):
            self.assertNotContains(respuesta, texto)

    def test_nombre_completo_de_negocio_y_primer_nombre_de_persona(self):
        negocios = (Usuario.Rol.TALLER, Usuario.Rol.PROVEEDOR, Usuario.Rol.TIENDA)
        for i, rol in enumerate(negocios, start=1):
            with self.subTest(rol=rol):
                usuario = self.usuario(i, "Nombre de persona", rol)
                ficha = Perfil.objects.create(tipo=rol, nombre=f"Negocio de prueba {i}", dueno=usuario)
                self.assertEqual(servicios.nombre_de(usuario), ficha.nombre)

        personas = (Usuario.Rol.MAQUINISTA, Usuario.Rol.CLIENTE, Usuario.Rol.MARCA)
        for i, rol in enumerate(personas, start=4):
            with self.subTest(rol=rol):
                usuario = self.usuario(i, "Nombre Apellido", rol)
                self.assertEqual(servicios.nombre_de(usuario), "Nombre")
                usuario.nombre = f"+51 {usuario.celular}"
                self.assertEqual(servicios.nombre_de(usuario), usuario.get_rol_display())

    def test_vista_previa_de_adjuntos_sin_nombre_de_archivo(self):
        foto = self.conversacion(self.usuario(1))
        otra = self.usuario(2)
        pdf = self.conversacion(otra)
        Mensaje.objects.create(conversacion=foto, autor=self.yo, adjunto="chat/imagen.webp", adjunto_nombre="imagen.webp")
        Mensaje.objects.create(conversacion=pdf, autor=otra, adjunto="chat/documento.pdf", adjunto_nombre="documento.pdf")

        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'class="ph ph-image" aria-hidden="true"></i> Foto')
        self.assertContains(respuesta, 'class="ph ph-file-pdf" aria-hidden="true"></i> PDF')
        self.assertContains(respuesta, "Tú:")
        self.assertNotContains(respuesta, "imagen.webp")
        self.assertNotContains(respuesta, "documento.pdf")

    def test_bandeja_limita_a_las_50_conversaciones_mas_recientes(self):
        ahora = timezone.now()
        antigua = self.conversacion(self.usuario(1), sin_leer=True, creado=ahora - timedelta(days=2))
        for i in range(2, 52):
            self.conversacion(self.usuario(i), creado=ahora - timedelta(minutes=i))

        respuesta = self.client.get(self.url)
        self.assertEqual(len(respuesta.context["conversaciones"]), 50)
        self.assertNotIn(antigua, respuesta.context["conversaciones"])
        self.assertContains(respuesta, "Todos 50")

    def test_consultas_iguales_con_una_y_nueve_conversaciones(self):
        zona = Zona.objects.create(nombre="Zona de prueba")

        def agregar_con_ficha(i):
            otro = self.usuario(i, rol=Usuario.Rol.PROVEEDOR)
            ficha = Perfil.objects.create(tipo="proveedor", nombre=f"Servicio de prueba {i}", dueno=otro, zona=zona)
            self.conversacion(otro, sin_leer=True, perfil=ficha)

        agregar_con_ficha(1)
        self.client.get(self.url)
        with CaptureQueriesContext(connection) as una:
            respuesta = self.client.get(self.url)
        self.assertEqual(len(respuesta.context["conversaciones"]), 1)
        for i in range(2, 10):
            agregar_con_ficha(i)
        with self.assertNumQueries(len(una)):
            respuesta = self.client.get(self.url)
        self.assertEqual(len(respuesta.context["conversaciones"]), 9)


class FechaBandejaTests(SimpleTestCase):
    def test_fecha_corta_segun_el_dia_local(self):
        ahora = datetime(2026, 12, 28, 3, 15, tzinfo=dt_timezone.utc)
        with timezone.override("America/Lima"), translation.override("es-pe"), patch.object(timezone, "now", return_value=ahora):
            self.assertEqual(fecha_bandeja(ahora), "22:15")
            self.assertEqual(fecha_bandeja(ahora - timedelta(days=1)), "Ayer")
            self.assertEqual(fecha_bandeja(ahora - timedelta(days=3)), "Jueves")
            self.assertEqual(fecha_bandeja(ahora - timedelta(days=7)), "20/12")
