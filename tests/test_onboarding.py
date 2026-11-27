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
        self.assertContains(r, "Primero tu cuenta, luego tu tipo")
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
        self.assertContains(r, "Qué haces")
        self.assertContains(r, "Tu nombre")
        self.assertContains(r, "Aquí verás qué harás con tu ficha.")
        self.assertContains(r, "cómo buscar información")
        self.assertContains(r, "?tour=buscar")
        for texto in ("Verás talleres que buscan tu oficio", "también puedes publicar avisos",
                      "Atajo: tu ficha de taller", "No creas ficha: publicas"):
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


class OnboardingDestinosTests(__import__("django.test").test.TestCase):
    """Council 26-11-2026: a dónde va cada uno tras «¿Qué haces aquí?» y que la ficha no se pierda."""

    def _usuario(self, cel):
        from cuentas.models import Usuario
        u = Usuario.objects.create_user(cel, f"Usuario {cel[-3:]}", password="chamba2026x")
        self.client.force_login(u)
        return u

    def test_cliente_sin_confirmar_va_directo_a_confirmar_celular(self):
        self._usuario("955000181")
        r = self.client.post("/cuenta/bienvenida/", {"nombre": "Ana", "rol": "cliente"})
        self.assertIn("/cuenta/verificar-celular/", r["Location"])

    def test_taller_nuevo_va_a_mi_ficha_y_maquinista_a_quien_contrata(self):
        self._usuario("955000182")
        r = self.client.post("/cuenta/bienvenida/", {"nombre": "Taller Ana", "rol": "taller"})
        self.assertEqual(r["Location"], "/mi-ficha/")
        self.client.logout()
        self._usuario("955000183")
        r = self.client.post("/cuenta/bienvenida/", {"nombre": "Luis", "rol": "personal"})
        self.assertIn("personal=1", r["Location"])

    def test_pasar_a_cliente_y_volver_a_taller_recupera_la_misma_ficha(self):
        from directorio.models import Perfil
        u = self._usuario("955000184")
        self.client.post("/cuenta/bienvenida/", {"nombre": "Taller Ana", "rol": "taller"})
        ficha = Perfil.objects.get(dueno=u)
        self.client.post("/cuenta/bienvenida/", {"nombre": "Taller Ana", "rol": "cliente"})
        ficha.refresh_from_db()
        self.assertEqual(ficha.dueno_id, u.pk)
        self.assertFalse(ficha.activo)
        self.client.post("/cuenta/bienvenida/", {"nombre": "Taller Ana", "rol": "taller"})
        self.assertEqual(Perfil.objects.filter(dueno=u).count(), 1)
        ficha.refresh_from_db()
        self.assertTrue(ficha.activo)


class OnboardingDesdeTourTests(__import__("django.test").test.TestCase):
    def test_bienvenida_con_next_a_si_misma_no_vuelve_a_bienvenida(self):
        from cuentas.models import Usuario
        u = Usuario.objects.create_user("955000185", "Usuario 185", password="chamba2026x")
        self.client.force_login(u)
        r = self.client.post("/cuenta/bienvenida/?next=/cuenta/bienvenida/", {"nombre": "Taller Ana", "rol": "taller",
                                                                               "next": "/cuenta/bienvenida/"})
        self.assertEqual(r["Location"], "/mi-ficha/")


class OnboardingJourneysTests(__import__("django.test").test.TestCase):
    """26-11-2026: un diálogo global, cada guía tagueada y toggle visible para activar/desactivar."""

    def test_dialogo_y_toggle_viven_en_todas_las_paginas(self):
        r = self.client.get(reverse("avisos:lista"))
        self.assertContains(r, 'id="tour-chambatex"')
        self.assertContains(r, 'data-onboarding-journey=""')
        self.assertContains(r, 'id="onboarding-toggle"')
        self.assertContains(r, 'aria-pressed="true"')
        self.assertContains(r, 'aria-label="Guías"')
        self.assertContains(r, 'data-onboarding-replay="elegir"')

    def test_cada_entrada_lleva_su_journey(self):
        html = self.client.get(reverse("inicio")).content.decode()
        for j, ruta in (("cuenta", "cuenta"), ("buscar", "buscar"), ("ficha", "ficha"), ("publicar", "publicar")):
            self.assertIn('data-ruta="%s" data-onboarding-journey="%s"' % (ruta, j), html.replace("\n", ""))
        self.assertIn('data-onboarding-journey="buscar" style="--i:0"', html)

    def test_mi_ficha_esta_tagueada_y_ofrece_replay(self):
        u = Usuario.objects.create_user("955000190", "Taller Guía", password="chamba2026x")
        self.client.force_login(u)
        r = self.client.get("/mi-ficha/")
        self.assertContains(r, 'data-onboarding-journey="ficha"')
        for marca in ("ficha-tipo", "ficha-foto", "ficha-datos", "ficha-guardar"):
            self.assertContains(r, 'data-tour="%s"' % marca)
        self.assertContains(r, 'data-onboarding-replay="ficha"')
        self.assertContains(r, "¿Cómo lleno mi ficha?")

    def test_bienvenida_taguea_el_rol_y_ofrece_la_guia_de_ficha(self):
        u = Usuario.objects.create_user("955000191", "Usuario 191", password="chamba2026x")
        self.client.force_login(u)
        r = self.client.get(reverse("cuentas:bienvenida"))
        self.assertContains(r, 'data-onboarding-journey="bienvenida"')
        self.assertContains(r, 'data-onboarding-rol="taller"')
        self.assertContains(r, 'data-onboarding-replay="ficha"')

    def test_ficha_datos_agrupa_nombre_y_zona_una_sola_vez(self):
        """claude 26-11-2026: la guía señala nombre + zona juntos; no se duplican ni se pierden campos."""
        u = Usuario.objects.create_user("955000192", "Taller Datos", password="chamba2026x")
        self.client.force_login(u)
        html = self.client.get("/mi-ficha/").content.decode()
        bloque = html.split('data-tour="ficha-datos"', 1)[1].split('data-tour="ficha-guardar"', 1)[0]
        self.assertIn('name="nombre"', bloque)
        self.assertIn('name="zona"', bloque)
        self.assertEqual(html.count('name="nombre"'), 1)
        self.assertEqual(html.count('name="zona"'), 1)

    def test_toggle_es_interruptor_con_estado_en_el_head(self):
        html = self.client.get(reverse("inicio")).content.decode()
        self.assertIn('class="onboarding-switch"', html)
        self.assertIn("chambatex-onboarding-activo", html.split("</head>", 1)[0])
