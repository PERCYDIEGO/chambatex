from io import BytesIO

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from chat.grupo import el_grupo
from chat.models import Mensaje
from chat.servicios import obtener_o_crear_directa, proponer
from comunidad.models import Post
from cuentas.models import Usuario
from directorio.models import Perfil, Verificacion, Zona
from directorio.verificacion import aprobar


FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ChatVisualTests(TestCase):
    @staticmethod
    def usuario(indice, nombre, rol=Usuario.Rol.CLIENTE):
        return Usuario.objects.create_user(f"9{indice:08d}", nombre, rol=rol, celular_verificado=True)

    @classmethod
    def setUpTestData(cls):
        cls.lector = cls.usuario(1, "Lector de prueba")
        cls.autor = cls.usuario(2, "AutorReservado ApellidoDePrueba", Usuario.Rol.MAQUINISTA)
        zona = Zona.objects.create(nombre="Zona de prueba del chat")
        cls.ficha = Perfil.objects.create(
            dueno=cls.autor, tipo="maquinista", nombre="FichaPrivadaDePrueba", zona=zona,
            avatar="avatares/chat-visual-prueba.webp",
        )
        cls.directa, _, _ = obtener_o_crear_directa(cls.lector, cls.autor)
        cls.grupo = el_grupo()
        cls.grupo.publico = True
        cls.grupo.preguntas = ""
        cls.grupo.save(update_fields=["publico", "preguntas"])

    def setUp(self):
        self.client.force_login(self.lector)
        self.url_grupo = reverse("chat:grupo")
        self.url_directa = reverse("chat:detalle", args=[self.directa.pk])

    def sondeo_grupo(self):
        respuesta = self.client.get(self.url_grupo, {"desde": 0}, **FETCH)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()["mensajes"]

    def test_anonimo_omite_nombre_ficha_y_avatar(self):
        post = Post.objects.create(autor=self.autor, titulo="¿Qué aguja uso?", tipo=Post.Tipo.PREGUNTA, anonimo=True)
        self.grupo.mensajes.create(autor=self.autor, post=post, tipo=Mensaje.Tipo.PREGUNTA, texto=post.titulo)

        pagina = self.client.get(self.url_grupo)
        self.assertEqual(pagina.status_code, 200)
        for html in (pagina.content.decode(), self.sondeo_grupo()[0]["html"]):
            self.assertIn('data-nombre="Anónimo"', html)
            self.assertIn(">A</span>", html)
            for dato in ("AutorReservado", self.ficha.nombre, self.ficha.get_absolute_url(), self.ficha.avatar.url):
                self.assertNotIn(dato, html)
            self.assertNotRegex(html, rf'data-(autor|usuario)(-id)?="{self.autor.pk}"')

    def test_avatar_de_ficha_en_grupo(self):
        self.grupo.mensajes.create(autor=self.autor, texto="Un mensaje del grupo")

        avatar = f'src="{self.ficha.avatar.url}" alt="AutorReservado"'
        self.assertContains(self.client.get(self.url_grupo), avatar)
        html = self.sondeo_grupo()[0]["html"]
        self.assertIn(avatar, html)
        self.assertIn(f'href="{self.ficha.get_absolute_url()}"', html)

    def test_avatar_de_ficha_y_rol_con_zona_en_cabecera_directa(self):
        respuesta = self.client.get(self.url_directa)
        self.assertContains(respuesta, f'src="{self.ficha.avatar.url}" alt="AutorReservado"')
        self.assertContains(respuesta, "Maquinista · Zona de prueba del chat")
        self.assertNotContains(respuesta, self.autor.celular)

    def test_miniatura_de_imagen_y_tarjeta_de_pdf(self):
        foto = BytesIO()
        Image.new("RGB", (16, 16), "white").save(foto, format="PNG")
        envio = self.client.post(reverse("chat:enviar", args=[self.directa.pk]), {
            "texto": "Muestra <tela>",
            "adjunto": SimpleUploadedFile("Muestra & tela.png", foto.getvalue(), content_type="image/png"),
        }, **FETCH)
        self.assertEqual(envio.status_code, 200)
        confirmado = envio.json()
        pdf = self.directa.mensajes.create(autor=self.autor, adjunto="chat/pedido.pdf", adjunto_nombre="Pedido.pdf")
        url_imagen = reverse("chat:adjunto", args=[confirmado["id"]])
        url_pdf = reverse("chat:adjunto", args=[pdf.pk])
        miniatura = f'src="{url_imagen}" loading="lazy" alt="Muestra &amp; tela.webp"'

        self.assertTrue(confirmado["ok"])
        self.assertIn(miniatura, confirmado["html"])
        self.assertIn("Muestra &lt;tela&gt;", confirmado["html"])
        archivo = self.client.get(url_imagen)
        archivo.close()
        self.assertEqual(archivo["Content-Type"], "image/webp")
        self.assertTrue(archivo["Content-Disposition"].startswith("inline"))

        respuesta = self.client.get(self.url_directa)
        self.assertContains(respuesta, f'class="chat-adj-foto" href="{url_imagen}"')
        self.assertContains(respuesta, miniatura)
        self.assertContains(respuesta, f'class="chat-adj-archivo" href="{url_pdf}"')
        self.assertContains(respuesta, "ph-file-pdf")
        self.assertNotContains(respuesta, f'src="{url_pdf}"')

    def test_aceptacion_en_vivo_entrega_la_tarjeta_actualizada(self):
        aprobar(Verificacion.objects.create(perfil=self.ficha))
        propuesta = proponer(self.directa, self.autor, que="Pedido de prueba", total=100)
        inicial = self.directa.mensajes.last()

        respuesta = self.client.post(reverse("chat:responder", args=[propuesta.pk]), {"accion": "aceptar"}, **FETCH)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()["ok"])
        sondeo = self.client.get(self.url_directa, {"desde": inicial.pk}, **FETCH).json()
        reemplazo = sondeo["mensajes"][0]["reemplazar"]
        self.assertEqual(reemplazo["id"], inicial.pk)
        self.assertIn("prop-aceptada", reemplazo["html"])

    def test_consultas_iguales_con_dos_y_diez_autores_con_ficha(self):
        def agregar_autores(desde, hasta):
            for indice in range(desde, hasta):
                autor = self.usuario(indice, f"Autor de prueba {indice}", Usuario.Rol.MAQUINISTA)
                Perfil.objects.create(dueno=autor, tipo="maquinista", nombre=f"Ficha de prueba {indice}")
                self.grupo.mensajes.create(autor=autor, texto="Mensaje con ficha")

        agregar_autores(10, 12)
        self.client.get(self.url_grupo)  # Calienta las cachés globales antes de medir.
        with CaptureQueriesContext(connection) as pagina_dos:
            respuesta = self.client.get(self.url_grupo)
        self.assertContains(respuesta, "Mensaje con ficha", count=5)  # texto y extracto por mensaje, más la fila abierta
        with CaptureQueriesContext(connection) as sondeo_dos:
            self.assertEqual(len(self.sondeo_grupo()), 2)

        agregar_autores(12, 20)
        with self.assertNumQueries(len(pagina_dos)):
            respuesta = self.client.get(self.url_grupo)
        self.assertContains(respuesta, "Mensaje con ficha", count=21)
        with self.assertNumQueries(len(sondeo_dos)):
            self.assertEqual(len(self.sondeo_grupo()), 10)
