"""El distintivo de administrador solo lo ve el superusuario (inicio y «Mi ficha»)."""
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario

MARCAS = ('class="menu-admin"', 'class="admin-sello"', 'class="admin-chip"', "istrador: mi cuenta")


class DistintivoAdminTests(TestCase):
    def _html(self, ruta, **campos):
        if campos:
            u = Usuario.objects.create_user("987654321", "Ana Taller", celular_verificado=True)
            Usuario.objects.filter(pk=u.pk).update(**campos)
            self.client.force_login(Usuario.objects.get(pk=u.pk))
        return self.client.get(ruta, follow=True).content.decode()

    def test_superusuario_lo_ve(self):
        html = self._html("/", is_staff=True, is_superuser=True)
        for marca in MARCAS:
            self.assertIn(marca, html)
        ficha = self.client.get(reverse("directorio:mi_ficha")).content.decode()
        self.assertIn('<span class="admin-chip">Admin</span></h1>', ficha)

    def test_los_demas_no(self):
        for ruta in ("/", reverse("directorio:mi_ficha")):
            for campos in ({}, {"is_staff": False}, {"is_staff": True}):
                with self.subTest(ruta=ruta, campos=campos):
                    self.client.logout()
                    Usuario.objects.all().delete()
                    html = self._html(ruta, **campos)
                    for marca in MARCAS:
                        self.assertNotIn(marca, html)
