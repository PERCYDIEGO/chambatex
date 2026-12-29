from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from chat import servicios
from chat.grupo import el_grupo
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
