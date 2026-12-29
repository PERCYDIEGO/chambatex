from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from chat import servicios
from chat.grupo import el_grupo
from comunidad.models import Post
from cuentas.models import Usuario

FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ListaAlLadoTests(TestCase):
    """La lista de chats va al lado del chat abierto, como en WhatsApp Web."""

    @classmethod
    def setUpTestData(cls):
        yo, otra, tercera = (
            Usuario.objects.create_user(f"90000000{n}", nombre, celular_verificado=True)
            for n, nombre in enumerate(("Persona de prueba", "Contacto abierto", "Contacto callado"), 1)
        )
        cls.yo = yo
        cls.conv, _, _ = servicios.obtener_o_crear_directa(yo, otra)
        cls.conv.mensajes.create(autor=otra, texto="Hola")
        el_grupo().participantes.create(usuario=yo)
        servicios.obtener_o_crear_directa(yo, tercera)

    def setUp(self):
        cache.clear()

    def test_chat_y_grupo_marcan_su_fila(self):
        self.client.force_login(self.yo)
        for url in (reverse("chat:detalle", args=[self.conv.pk]), reverse("chat:grupo")):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertContains(r, f'class="chat-item" href="{url}" aria-current="page"', count=1)
                self.assertContains(r, "<h1", count=1)
                self.assertNotContains(r, "Contacto callado")

    def test_el_sondeo_no_trae_la_lista(self):
        self.client.force_login(self.yo)
        r = self.client.get(reverse("chat:detalle", args=[self.conv.pk]), {"desde": 0}, **FETCH)
        self.assertNotContains(r, "chat-bandeja")

    def test_visitante_no_recibe_la_lista(self):
        self.assertNotIn("chat-bandeja", self.client.get(reverse("chat:grupo")).content.decode())

    def test_la_vista_previa_dice_quien_escribio_y_cuida_al_anonimo(self):
        self.client.force_login(self.yo)
        abierto = " ".join(self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode().split())
        self.assertIn('<p class="chat-previa"> Hola </p>', abierto)
        otra = Usuario.objects.get(nombre="Contacto abierto")
        mensaje = el_grupo().mensajes.create(autor=otra, texto="¿Quién corta?")
        previa = lambda: " ".join(self.client.get(reverse("chat:bandeja")).content.decode().split())
        self.assertIn(f"{servicios.nombre_de(otra)}: ¿Quién corta?", previa())
        mensaje.post = Post.objects.create(autor=otra, tipo=Post.Tipo.PREGUNTA, titulo="¿Quién corta?", anonimo=True)
        mensaje.save()
        self.assertIn("Anónimo: ¿Quién corta?", previa())
        self.assertNotIn(f"{servicios.nombre_de(otra)}: ¿Quién corta?", previa())

    def test_con_mi_propuesta_pendiente_verificar_no_es_el_boton_principal(self):
        otra = Usuario.objects.get(nombre="Contacto abierto")
        for autor, texto, principal in ((self.yo, "para cerrar el trato", False), (otra, "para aceptar", True)):
            with self.subTest(texto=texto):
                self.conv.propuestas.all().delete()
                self.conv.propuestas.create(autor=autor, que="100 polos")
                Usuario.objects.filter(pk=self.yo.pk).update(rol="taller")
                self.client.force_login(self.yo)
                r = self.client.get(reverse("chat:detalle", args=[self.conv.pk]))
                self.assertContains(r, texto)
                (self.assertContains if principal else self.assertNotContains)(r, 'class="btn btn-sm btn-primary"')
