"""Percy 25-11-2026: onboarding visible, con una ruta por rol y tres pasos en la bienvenida."""
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario


class OnboardingPortadaTests(TestCase):
    def test_portada_ofrece_rutas_y_guia_reusable(self):
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, "Por dónde empiezo")
        self.assertContains(r, "Ver la guía")
        self.assertContains(r, 'id="tour-chambatex"')
        for ruta in ("chamba", "taller", "servicio", "publicar"):
            self.assertContains(r, 'data-ruta="%s"' % ruta)
        # sin JS la explicación clásica sigue en la página
        self.assertContains(r, "Así de fácil")

    def test_recorrido_cubre_los_tres_pasos(self):
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, 'data-tour-panel="elegir"')
        self.assertContains(r, 'data-tour-panel="pasos"')
        self.assertContains(r, "data-tour-siguiente")
        self.assertContains(r, "data-tour-atras")
        self.assertContains(r, "data-tour-saltar")


class OnboardingBienvenidaTests(TestCase):
    def test_cartilla_y_consecuencia_de_cada_opcion(self):
        u = Usuario.objects.create_user("999111222", "Prueba", password="Costura2026")
        self.client.force_login(u)
        r = self.client.get(reverse("cuentas:bienvenida"))
        self.assertContains(r, "Tus primeros pasos")
        self.assertContains(r, "Tu rol")
        self.assertContains(r, "Tu nombre")
        self.assertContains(r, "Aquí verás qué harás con tu ficha.")
        for texto in ("Verás talleres que buscan tu oficio", "Tu ficha aparecerá cuando alguien busque",
                      "Podrás publicar avisos", "Publicarás lo que necesitas"):
            self.assertContains(r, texto)
