from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from chat import grupo, servicios
from chat.models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta
from cuentas.models import Usuario
from directorio.models import Perfil


FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ChatWhatsappTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.yo = cls.usuario(1, "Persona de prueba", Usuario.Rol.TALLER)
        cls.otra = cls.usuario(2, "Contacto de prueba", Usuario.Rol.PROVEEDOR)
        Perfil.objects.create(dueno=cls.otra, tipo="proveedor", nombre="Ángela de prueba")
        cls.conv, _, _ = servicios.obtener_o_crear_directa(cls.yo, cls.otra)

    @staticmethod
    def usuario(numero, nombre, rol=Usuario.Rol.CLIENTE):
        return Usuario.objects.create_user(f"900000{numero:03d}", nombre, rol=rol, celular_verificado=True)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.yo)
        self.detalle = reverse("chat:detalle", args=[self.conv.pk])
        self.enviar = reverse("chat:enviar", args=[self.conv.pk])
        self.bandeja = reverse("chat:bandeja")

    def mensaje(self, autor, texto="", **campos):
        return self.conv.mensajes.create(autor=autor, texto=texto, **campos)

    def sondeo(self, desde=0):
        return self.client.get(self.detalle, {"desde": desde}, **FETCH).json()

    def citar(self, mensaje_id):
        return self.client.post(self.enviar, {"texto": "Esta es mi respuesta.", "responde_a": mensaje_id}, **FETCH)

    def test_cita_valida_con_nombre_publico_y_extracto(self):
        original = self.mensaje(self.otra, "<b>" + "a" * 100)
        datos = self.citar(original.pk).json()

        self.assertTrue(datos["ok"])
        self.assertEqual(Mensaje.objects.get(pk=datos["id"]).responde_a, original)
        self.assertIn(f'<a class="chat-cita" href="#msg-{original.pk}">', datos["html"])
        self.assertIn("<b>Ángela de prueba</b>", datos["html"])
        self.assertIn("<span>&lt;b&gt;" + "a" * 76 + "…</span>", datos["html"])
        self.assertNotIn("<span><b>", datos["html"])
        detalle = self.client.get(self.detalle)
        self.assertContains(detalle, f'id="msg-{original.pk}"')
        self.assertContains(detalle, f'data-responder="{original.pk}"')
        self.assertContains(detalle, 'aria-label="Responder al mensaje de Ángela de prueba:')

    def test_citas_de_foto_archivo_y_propuesta(self):
        propuesta = Propuesta.objects.create(conversacion=self.conv, autor=self.yo, que="Muestra de prueba")
        casos = (
            (self.mensaje(self.yo, adjunto="chat/muestra.webp"), "Foto"),
            (self.mensaje(self.yo, adjunto="chat/muestra.pdf"), "Archivo"),
            (self.mensaje(self.yo, tipo=Mensaje.Tipo.PROPUESTA, propuesta=propuesta), "Propuesta · Muestra de prueba"),
        )
        for original, extracto in casos:
            with self.subTest(extracto=extracto):
                datos = self.citar(original.pk).json()
                self.assertTrue(datos["ok"])
                self.assertIn("<b>Tú</b>", datos["html"])
                self.assertIn(f"<span>{extracto}</span>", datos["html"])

    def test_rechaza_citas_de_otra_conversacion_y_de_sistema(self):
        ajena, _, _ = servicios.obtener_o_crear_directa(self.otra, self.usuario(3, "Persona ajena de prueba"))
        original = ajena.mensajes.create(autor=self.otra, texto="Texto de otra conversación")
        sistema = self.mensaje(self.otra, "Aviso del chat", tipo=Mensaje.Tipo.SISTEMA)
        for mensaje_id in (original.pk, sistema.pk, "²", "9" * 40):
            with self.subTest(mensaje_id=mensaje_id):
                respuesta = self.citar(mensaje_id)
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(respuesta.json()["errores"], ["Ese mensaje ya no está disponible."])
        self.assertEqual(self.conv.mensajes.count(), 1)

    def test_cita_oculta_se_omite_y_se_rechaza(self):
        original = self.mensaje(self.otra, "Este texto deja de verse")
        self.mensaje(self.yo, "Una respuesta visible", responde_a=original)
        Mensaje.objects.filter(pk=original.pk).update(oculto=True)

        detalle = self.client.get(self.detalle)
        self.assertContains(detalle, "Una respuesta visible")
        self.assertNotContains(detalle, f'href="#msg-{original.pk}"')
        self.assertNotContains(detalle, original.texto)
        self.assertNotIn(original.texto, self.sondeo()["mensajes"][0]["html"])
        respuesta = self.citar(original.pk)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["errores"], ["Ese mensaje ya no está disponible."])
        self.assertEqual(self.conv.mensajes.count(), 2)

    def test_palomitas_y_leido_id_segun_fecha_en_detalle_sondeo_y_bandeja(self):
        ahora = timezone.now()
        posterior = self.mensaje(self.yo, "Todavía sin leer", creado=ahora + timedelta(microseconds=1))
        anterior = self.mensaje(self.yo, "Ya leído", creado=ahora)
        propuesta = Propuesta.objects.create(conversacion=self.conv, autor=self.yo, que="Muestra de prueba")
        ultima = self.mensaje(self.yo, tipo=Mensaje.Tipo.PROPUESTA, propuesta=propuesta,
                              creado=ahora + timedelta(seconds=1))
        otro_mensaje = self.mensaje(self.otra, "De la otra persona", creado=ahora - timedelta(seconds=1))

        self.assertContains(self.client.get(self.detalle), '>Enviado</span>', count=4)  # 3 y la fila abierta
        self.assertContains(self.client.get(self.bandeja), '>Enviado</span>', count=1)
        self.assertIsNone(self.sondeo(ultima.pk)["leido_id"])

        servicios.marcar_leido(self.conv, self.otra, anterior.creado)
        sondeo = self.sondeo()
        self.assertEqual(sondeo["leido_id"], anterior.pk)
        self.assertEqual(sondeo["leido_hasta"], anterior.creado.isoformat(timespec="microseconds"))
        estados = {m["id"]: m["html"] for m in sondeo["mensajes"]}
        self.assertIn(f'data-creado="{sondeo["leido_hasta"]}" data-leido', estados[anterior.pk])
        self.assertIn(">Leído</span>", estados[anterior.pk])
        self.assertIn(">Enviado</span>", estados[posterior.pk])
        self.assertNotIn('class="chat-palomitas"', estados[otro_mensaje.pk])

        self.client.force_login(self.otra)
        self.client.get(self.detalle)
        self.client.force_login(self.yo)
        self.assertEqual(self.sondeo(ultima.pk)["leido_id"], ultima.pk)
        self.assertContains(self.client.get(self.detalle), '>Leído</span>', count=4)
        self.assertContains(self.client.get(self.bandeja), '>Leído</span>', count=1)

    def test_bloqueo_suprime_la_lectura(self):
        mensaje = self.mensaje(self.yo, "Mensaje de prueba")
        servicios.marcar_leido(self.conv, self.otra, mensaje.creado)
        for bloqueador, bloqueado in ((self.otra, self.yo), (self.yo, self.otra)):
            with self.subTest(bloqueador=bloqueador):
                bloqueo = Bloqueo.objects.create(bloqueador=bloqueador, bloqueado=bloqueado)
                self.assertContains(self.client.get(self.detalle), '>Enviado</span>', count=2)
                self.assertContains(self.client.get(self.bandeja), '>Enviado</span>', count=1)
                self.assertIsNone(self.sondeo(mensaje.pk)["leido_id"])
                bloqueo.delete()

    def test_busca_nombre_publico_sin_tilde_y_conserva_filtro(self):
        self.mensaje(self.otra, "Texto de prueba")
        respuesta = self.client.get(self.bandeja, {"q": "ANGELA", "ver": "sin_leer"})
        self.assertEqual(respuesta.context["conversaciones"], [self.conv])
        self.assertContains(respuesta, "Ángela de prueba")
        self.assertContains(respuesta, 'role="search"')
        self.assertContains(respuesta, 'maxlength="80"')
        self.assertContains(respuesta, 'name="ver" value="sin_leer"')
        self.assertContains(respuesta, 'href="?ver=sin_leer&amp;q=ANGELA" aria-current="page"')
        filtrada = self.client.get(self.bandeja, {"q": "ANGELA", "ver": "cerrados"})
        self.assertContains(filtrada, "No encontramos «ANGELA». Prueba con otro nombre o palabra.")

    def test_busca_por_texto_y_muestra_el_mensaje_en_la_previa(self):
        hallado = self.mensaje(self.otra, "Este es el catálogo de prueba")
        reciente = self.mensaje(self.yo, "Este se envió después")
        respuesta = self.client.get(self.bandeja, {"q": "CATALOGO"})
        self.assertEqual(respuesta.context["conversaciones"][0].ultimo, hallado)
        self.assertContains(respuesta, hallado.texto)
        self.assertNotContains(respuesta, reciente.texto)

    def test_busqueda_omite_mensajes_ocultos_y_ajenos(self):
        self.mensaje(self.otra, "Palabraoculta", oculto=True)
        self.mensaje(self.otra, "Conversación visible")
        ajena, _, _ = servicios.obtener_o_crear_directa(self.otra, self.usuario(3, "Persona ajena de prueba"))
        ajena.mensajes.create(autor=self.otra, texto="Palabraajena")
        for consulta in ("palabraoculta", "palabraajena"):
            with self.subTest(consulta=consulta):
                respuesta = self.client.get(self.bandeja, {"q": consulta})
                self.assertEqual(respuesta.context["conversaciones"], [])
                self.assertContains(respuesta, f"No encontramos «{consulta}». Prueba con otro nombre o palabra.")
                self.assertContains(respuesta, f'href="{self.bandeja}">Ver todos los chats</a>')

    def test_busqueda_no_sale_de_las_50_conversaciones(self):
        self.mensaje(self.otra, "Coincidencia antigua", creado=timezone.now() - timedelta(days=1))
        for _ in range(50):
            conv = Conversacion.objects.create(creado_por=self.yo)
            Participante.objects.create(conversacion=conv, usuario=self.yo)
            conv.mensajes.create(autor=self.yo, texto="Conversación más reciente")
        respuesta = self.client.get(self.bandeja, {"q": "Coincidencia antigua"})
        self.assertEqual(respuesta.context["conversaciones"], [])

    def test_grupo_coincide_por_titulo_y_no_lleva_palomitas(self):
        conv = grupo.el_grupo()
        conv.titulo = "Grupo de práctica"
        conv.save(update_fields=["titulo"])
        Participante.objects.create(conversacion=conv, usuario=self.yo)
        conv.mensajes.create(autor=self.yo, texto="Mensaje de grupo de prueba")
        respuesta = self.client.get(self.bandeja, {"q": "PRACTICA"})
        self.assertContains(respuesta, conv.titulo)
        self.assertNotContains(respuesta, 'class="chat-palomitas"')
        self.assertNotContains(self.client.get(reverse("chat:grupo")), 'class="chat-palomitas"')

    def test_consultas_de_detalle_constantes_con_varias_citas(self):
        original = self.mensaje(self.otra, "Mensaje con nombre de ficha")
        self.mensaje(self.yo, "Mensaje sin citar")
        self.client.get(self.detalle)
        with CaptureQueriesContext(connection) as consultas:
            respuesta = self.client.get(self.detalle)
        self.assertNotContains(respuesta, 'class="chat-cita"')

        self.mensaje(self.yo, "Primera cita", responde_a=original)
        for i in range(9):
            otro = self.mensaje(self.otra, f"Original {i}")
            self.mensaje(self.yo, f"Respuesta {i}", responde_a=otro)
        with self.assertNumQueries(len(consultas)):
            respuesta = self.client.get(self.detalle)
        self.assertContains(respuesta, 'class="chat-cita"', count=10)
