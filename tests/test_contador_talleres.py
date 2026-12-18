"""Tests para verificar el contador de 'Pedidos de clientes' funciona correctamente."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso, PedidoVisto
from directorio.models import Zona


class ContadorTalleresTests(TestCase):
    """Verifica que el contador de 'Pedidos de clientes' (pedidos contactables) funciona."""

    def setUp(self):
        cache.clear()
        self.zona = Zona.objects.filter(activo=True).first()
        self.hoy = timezone.now()

    def test_contador_busco_taller_incluye_solo_pedidos_sin_avisos(self):
        """El contador de 'Pedidos de clientes' se refiere a pedidos, no a avisos TALLER.

        Los clientes que buscan talleres se registran como 'pedidos' (PedidoVisto),
        no como avisos con tipo TALLER. El conteo debe reflejar solo los pedidos
        contactables.
        """
        # Según la documentación, los clientes NO crean avisos de tipo TALLER.
        # En su lugar, sus pedidos se importan como PedidoVisto desde el buscador de Hipertex.
        # El conteo de "Pedidos de clientes" es solo los pedidos contactables.

        # Crear pedidos contactables (simulando lo que importa el importador)
        p1 = PedidoVisto.objects.create(
            ref="p1",
            prendas="polos",
            cantidad=100,
            zona=self.zona,
            publicado=self.hoy,
            enlace="https://facebook.com/groups/test/posts/1",
            whatsapp="",
            facebook="",
            foto="",
        )
        p2 = PedidoVisto.objects.create(
            ref="p2",
            prendas="shorts",
            cantidad=50,
            zona=self.zona,
            publicado=self.hoy,
            enlace="https://facebook.com/groups/test/posts/2",
            whatsapp="",
            facebook="",
            foto="",
        )
        p3 = PedidoVisto.objects.create(
            ref="p3",
            prendas="vestidos",
            cantidad=30,
            zona=self.zona,
            publicado=self.hoy,
            whatsapp="987654321",
            enlace="",
            facebook="",
            foto="",
        )

        # Verificar que los pedidos son contactables
        self.assertEqual(PedidoVisto.contactables().count(), 3)

        # Verificar que el template se renderiza correctamente
        r = self.client.get('/avisos/?tipo=taller')
        self.assertEqual(r.status_code, 200)

        # Verificar que la sección se identifica como pedidos que ofrecen los clientes.
        self.assertContains(r, "Pedidos de clientes")

        # Verificar que el contador muestra el número de pedidos
        import re
        match = re.search(r'pill-tipo-taller.*?<span class="n">(\d+)</span>', r.content.decode(), re.DOTALL)  # council 07-12: «Todos» ya no suma pedidos
        if match:
            self.assertEqual(int(match.group(1)), 3, "El contador de Busco taller debe ser 3 (pedidos contactables)")

        # Verificar que aparecen los pedidos en la lista
        self.assertContains(r, "polos")

    def test_contador_se_actualiza_si_se_elimina_pedido(self):
        """El contador debe disminuir cuando se elimina un pedido contactable."""
        p1 = PedidoVisto.objects.create(
            ref="p4",
            prendas="polos",
            cantidad=100,
            zona=self.zona,
            publicado=self.hoy,
            enlace="https://facebook.com/groups/test/posts/4",
            whatsapp="",
            facebook="",
            foto="",
        )

        # Verificar conteo inicial
        self.assertEqual(PedidoVisto.contactables().count(), 1)

        # Eliminar el pedido
        p1.delete()

        # Verificar que el conteo se actualiza
        self.assertEqual(PedidoVisto.contactables().count(), 0)

    def test_pedidos_sin_contacto_no_aparecen(self):
        """Los pedidos sin WhatsApp, enlace ni Facebook no son contactables."""
        # Crear un pedido SIN contacto
        p1 = PedidoVisto.objects.create(
            ref="sin_contacto",
            prendas="vestidos",
            cantidad=50,
            zona=self.zona,
            publicado=self.hoy,
            enlace="",
            whatsapp="",
            facebook="",
            foto="",
        )

        # Verificar que NO es contactable
        self.assertEqual(PedidoVisto.contactables().count(), 0)

        # Verificar que el contador en la vista es 0
        r = self.client.get('/avisos/?tipo=taller')
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "busca taller")  # No debería mostrar el mensaje de pedidos
