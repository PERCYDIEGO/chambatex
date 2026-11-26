"""Percy 25-11-2026: onboarding visible, con una ruta por rol y tres pasos en la bienvenida."""
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario


class OnboardingPortadaTests(TestCase):
    def test_portada_ofrece_rutas_y_guia_reusable(self):
        r = self.client.get(reverse("inicio"))
        # council UI+UX 25-11-2026: la franja «Por dónde empiezo» pasó a un enlace bajo los atajos
        self.assertContains(r, "¿Primera vez? Mira cómo funciona")
        self.assertNotContains(r, "Por dónde empiezo")
        # cada paso apunta a UNA tarjeta: «Busco trabajo» tiene su propio data-tour
        self.assertContains(r, 'data-tour="chamba"')
        self.assertContains(r, 'data-tour="taller"')
        self.assertContains(r, 'id="tour-chambatex"')
        for ruta in ("chamba", "taller", "servicio", "publicar"):
            self.assertContains(r, 'data-ruta="%s"' % ruta)
        for ruta in ("cuenta", "buscar"):
            self.assertContains(r, 'data-ruta="%s"' % ruta)
        self.assertContains(r, "Primero tu cuenta, luego tu búsqueda")
        self.assertContains(r, "Crear mi cuenta")
        self.assertContains(r, "Buscar información")
        # sin JS la explicación clásica sigue en la página
        self.assertContains(r, "Así de fácil")

    def test_tarjetas_de_la_portada_llevan_su_tipo_para_la_guia(self):
        from django.core.cache import cache
        from django.utils import timezone
        from directorio.models import Perfil, Zona

        cache.clear()
        zona = Zona.objects.first() or Zona.objects.create(nombre="Zona Guía", slug="zona-guia")
        Perfil.objects.create(
            tipo="taller", nombre="Taller Guía", origen="importado", zona=zona,
            ultimo_anuncio=timezone.localdate(),
            enlaces=[{"url": "https://ejemplo.test/taller-guia", "img": "taller-guia.webp"}],
            da_servicio=True,
        )
        html = self.client.get(reverse("inicio")).content.decode()
        self.assertIn('data-tipo="taller"', html)
        self.assertIn('href="/talleres/', html)

    def test_recorrido_cubre_los_tres_pasos(self):
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, 'data-tour-panel="elegir"')
        self.assertContains(r, 'data-tour-panel="pasos"')
        self.assertContains(r, "data-tour-siguiente")
        self.assertContains(r, "data-tour-atras")
        self.assertContains(r, "data-tour-saltar")


class OnboardingCuentaTests(TestCase):
    def test_entrar_lleva_a_crear_cuenta_con_marcador(self):
        r = self.client.get(reverse("cuentas:entrar"))
        self.assertContains(r, "Crear mi cuenta gratis")
        self.assertContains(r, 'data-tour="crear-cuenta"')


class OnboardingBienvenidaTests(TestCase):
    def test_cartilla_y_consecuencia_de_cada_opcion(self):
        u = Usuario.objects.create_user("999111222", "Prueba", password="Costura2026")
        self.client.force_login(u)
        r = self.client.get(reverse("cuentas:bienvenida"))
        self.assertContains(r, "Tus primeros pasos")
        self.assertContains(r, "Tu rol")
        self.assertContains(r, "Tu nombre")
        self.assertContains(r, "Aquí verás qué harás con tu ficha.")
        self.assertContains(r, "cómo buscar información")
        self.assertContains(r, "?tour=buscar")
        for texto in ("Verás talleres que buscan tu oficio", "Tu ficha aparecerá cuando alguien busque",
                      "Podrás publicar avisos", "Publicarás lo que necesitas"):
            self.assertContains(r, texto)


class PizarraPortadaTests(TestCase):
    """La pizarra de carteles reemplaza al muro que se deslizaba (council UI+UX 25-11-2026)."""

    def test_carteles_con_oficio_y_sin_busca_personal_a_secas(self):
        from django.core.cache import cache
        from django.utils import timezone
        from directorio.models import Especialidad, Perfil, Zona
        cache.clear()
        zona = Zona.objects.first() or Zona.objects.create(nombre="Zona Prueba", slug="zona-prueba")
        remalle = Especialidad.objects.filter(nombre__iexact="Remalladora").first() or Especialidad.objects.create(nombre="Remalladora", slug="remalladora-prueba")
        hoy = timezone.localdate()
        for i in range(8):
            p = Perfil.objects.create(tipo="taller", nombre=f"Taller {i}", origen="importado", zona=zona, ultimo_anuncio=hoy,
                                      da_servicio=True)
            p.busca_personal.add(remalle)
        r = self.client.get(reverse("inicio"))
        html = r.content.decode()
        self.assertIn("data-pizarra", html)
        self.assertIn("Se necesita", html)
        self.assertIn(remalle.nombre, html)
        self.assertNotIn('class="muro"', html)
        # Mural de avisos (Percy 25-11-2026): 7 a la vista + 1 en reserva para rotar
        self.assertIn("Mural de avisos", html)
        self.assertEqual(html.count('<li class="cartel">'), 8)
        self.assertIn("data-pizarra-reserva", html)
        self.assertIn('<h2 id="pz-t"', html)
        self.assertNotIn("Escribir por WhatsApp", html)
        self.assertNotIn("{#", html)  # comentario de plantilla mal cerrado  # el clic lleva al anuncio, no a WhatsApp
