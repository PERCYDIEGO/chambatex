"""Percy 25-11-2026: onboarding visible, con una ruta por rol y tres pasos en la bienvenida."""
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario

def _foto():
    """Desde 03-12-2026 el pedido del cliente exige foto de la muestra."""
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image
    b = BytesIO()
    Image.new("RGB", (400, 300), (10, 120, 200)).save(b, "JPEG")
    return SimpleUploadedFile("muestra.jpg", b.getvalue(), content_type="image/jpeg")



class OnboardingPortadaTests(TestCase):
    def test_portada_ofrece_rutas_y_guia_reusable(self):
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, "Ver guía rápida")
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
        self.assertContains(r, "Publica gratis en 3 pasos")

    def test_tarjetas_de_la_portada_llevan_su_tipo_para_la_guia(self):
        from django.core.cache import cache
        from django.utils import timezone
        from directorio.models import Perfil, Zona

        cache.clear()
        zona = Zona.objects.first() or Zona.objects.create(nombre="Zona Guía", slug="zona-guia")
        Perfil.objects.create(
            tipo="taller", nombre="Taller Guía", origen="importado", zona=zona,
            dueno=__import__("cuentas.models", fromlist=["Usuario"]).Usuario.objects.create_user("981110003", "Taller Guía"),
            ultimo_anuncio=timezone.localdate(),
            enlaces=[{"url": "https://ejemplo.test/taller-guia", "img": "taller-guia.webp"}],
            da_servicio=True,
        )
        # 30-11-2026: la portada quedó en 5 bloques; las tarjetas con su tipo viven en el buscador
        self.assertIn('data-tipo="taller"', self.client.get("/talleres/").content.decode())
        html = self.client.get(reverse("inicio")).content.decode()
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
        # cuenta nueva: Bienvenida es el paso 2 de 3, sin enlaces que distraigan (alta 27-11-2026)
        u = Usuario.objects.create_user("999111222", "Usuario 222", password="Costura2026")
        self.client.force_login(u)
        r = self.client.get(reverse("cuentas:bienvenida"))
        self.assertContains(r, "Paso 2 de 3")
        self.assertContains(r, "Qué haces")
        self.assertContains(r, "Aquí verás qué harás con tu ficha.")
        self.assertNotContains(r, "?tour=buscar")
        for texto in ("Verás talleres que buscan tu oficio", "también puedes publicar avisos",
                      "Atajo: tu ficha de taller", "No creas ficha: publicas"):
            self.assertContains(r, texto)

    def test_mi_ficha_no_vuelve_a_preguntar_el_tipo(self):
        """Claude 27-11-2026: el tipo se elige una vez en Bienvenida; en Mi ficha queda plegado para cambiarlo."""
        from directorio.models import Perfil
        u = Usuario.objects.create_user("999111226", "Rosa", password="Costura2026", rol="taller")
        Perfil.objects.create(tipo="taller", nombre="Rosa", dueno=u)
        self.client.force_login(u)
        r = self.client.get(reverse("directorio:mi_ficha"))
        self.assertContains(r, "tipo-ficha-plegado")
        self.assertContains(r, "Tu ficha: <b>")
        self.assertContains(r, "Cambiar tipo de ficha")

    def test_el_primer_paso_de_cuenta_apunta_a_crear_en_la_portada(self):
        js = (Path(settings.BASE_DIR) / "static/js/chambatex.js").read_text(encoding="utf-8")
        self.assertRegex(js, r"""cuenta: \[\s*(?://[^\n]*\n\s*)*\{[^}]*sel: '\[data-tour="crear-cuenta"\]'""")
        self.assertContains(self.client.get("/"), 'data-tour="crear-cuenta"')

    def test_la_franja_de_instalacion_no_usa_alerta_ni_clase_huerfana(self):
        r = self.client.get("/")
        self.assertContains(r, 'id="franja-instalar"')
        franja = r.content.decode().split('id="franja-instalar"', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("alert(", franja)
        self.assertNotContains(r, "aviso-prueba-x")

    def test_guia_no_pide_el_tipo_antes_de_la_cuenta(self):
        r = self.client.get("/")
        self.assertNotContains(r, "data-tour-roles")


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
        self.assertNotIn("Aviso de Taller 0", html)
        self.assertNotIn('class="muro"', html)
        # Mural de avisos (Percy 25-11-2026): 7 a la vista + 1 en reserva para rotar
        self.assertIn("Lo nuevo de hoy", html)  # 30-11-2026: el mural se titula «Lo nuevo de hoy»
        self.assertEqual(html.count('<li class="cartel">'), 8)
        self.assertIn("data-pizarra-reserva", html)
        self.assertIn('<h2 id="pz-t"', html)
        self.assertNotIn("Escribir por WhatsApp", html)
        self.assertNotIn("{#", html)  # comentario de plantilla mal cerrado  # el clic lleva al anuncio, no a WhatsApp

    def test_cartel_lleva_al_aviso_exacto_del_taller(self):
        import re
        from datetime import timedelta
        from django.core.cache import cache
        from django.utils import timezone
        from avisos.models import Aviso
        from directorio.models import Perfil, Zona
        cache.clear()
        zona = Zona.objects.first() or Zona.objects.create(nombre="Zona Mural", slug="zona-mural")
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller Mural QA", origen="importado", zona=zona,
                                       ultimo_anuncio=timezone.localdate(), da_servicio=True)
        aviso = Aviso.objects.create(tipo="personal", titulo="Busco rectista QA", detalle="x", perfil=perfil,
                                     origen="importado", vence=timezone.now() + timedelta(days=2))
        html = self.client.get(reverse("inicio")).content.decode()
        enlace = re.search(r'<li class="cartel">\s*<a href="([^"]+)"', html)
        self.assertTrue(enlace)
        self.assertEqual(enlace.group(1), f"{perfil.get_absolute_url()}#aviso-{aviso.pk}")
        self.assertIn("Busco rectista QA", html)
        self.assertNotIn("Aviso de Taller Mural QA", html)

    def test_cartel_sin_zona_no_rompe_la_portada(self):
        from datetime import timedelta
        from django.core.cache import cache
        from django.utils import timezone
        from avisos.models import Aviso
        from directorio.models import Perfil
        cache.clear()
        perfil = Perfil.objects.create(tipo="taller", nombre="Taller sin zona", origen="importado",
                                       ultimo_anuncio=timezone.localdate(), da_servicio=True)
        Aviso.objects.create(tipo="personal", titulo="Busco cosmetadora sin zona", detalle="x", perfil=perfil,
                             origen="importado", vence=timezone.now() + timedelta(days=2))
        r = self.client.get(reverse("inicio"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("Busco cosmetadora sin zona", r.content.decode())
        self.assertIn("en Lima", r.content.decode())


class OnboardingDestinosTests(__import__("django.test").test.TestCase):
    """Council 26-11-2026: a dónde va cada uno tras «¿Qué haces aquí?» y que la ficha no se pierda."""

    def _usuario(self, cel):
        from cuentas.models import Usuario
        u = Usuario.objects.create_user(cel, f"Usuario {cel[-3:]}", password="chamba2026x")
        self.client.force_login(u)
        return u

    def test_todos_los_perfiles_nuevos_van_al_paso_3(self):
        """Alta en 3 pasos (27-11-2026): tras «¿Qué haces?» todos siguen a su paso 3, también el cliente."""
        for cel, rol in (("955000181", "cliente"), ("955000182", "taller"), ("955000183", "personal"), ("955000186", "servicio")):
            self.client.logout()
            self._usuario(cel)
            r = self.client.post("/cuenta/bienvenida/", {"nombre": f"Ana {cel}", "rol": rol})  # nombres únicos
            self.assertEqual(r["Location"], "/cuenta/empecemos/", rol)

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
        self.assertEqual(r["Location"], "/cuenta/empecemos/")


class OnboardingJourneysTests(__import__("django.test").test.TestCase):
    """26-11-2026: un diálogo global, cada guía tagueada y toggle visible para activar/desactivar."""

    def test_dialogo_y_toggle_viven_en_todas_las_paginas(self):
        r = self.client.get(reverse("avisos:lista"))
        self.assertContains(r, 'id="tour-chambatex"')
        self.assertContains(r, 'data-onboarding-journey=""')
        self.assertContains(r, 'id="onboarding-toggle"')
        self.assertContains(r, 'aria-pressed="true"')
        self.assertContains(r, "data-onboarding-toggle")  # 30-11-2026: el interruptor vive en la Ayuda
        self.assertContains(r, 'id="ayuda-chambatex"')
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
        u = Usuario.objects.create_user("955000191", "Taller Ya", password="chamba2026x")  # cuenta existente: fuera del alta
        self.client.force_login(u)
        r = self.client.get(reverse("cuentas:bienvenida"))
        self.assertContains(r, 'data-onboarding-journey="bienvenida"')
        self.assertContains(r, 'data-onboarding-rol="taller"')
        self.assertContains(r, 'data-onboarding-replay="ficha"')
        self.assertNotContains(r, "Paso 2 de 3")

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


class AltaTresPasosTests(TestCase):
    """Claude 27-11-2026 (flujo aprobado por Percy): cuenta → qué haces → lo básico, sin pedir dos veces lo mismo."""

    def _alta(self, cel, rol, nombre="Ana"):
        u = Usuario.objects.create_user(cel, f"Usuario {cel[-3:]}", password="Costura2026")
        self.client.force_login(u)
        self.client.post(reverse("cuentas:bienvenida"), {"nombre": nombre, "rol": rol})
        u.refresh_from_db()
        return u

    def _zona(self):
        from directorio.models import Zona
        return Zona.objects.filter(activo=True).first() or Zona.objects.create(nombre="Zona Alta", slug="zona-alta")

    def test_crear_cuenta_es_el_paso_1(self):
        r = self.client.get(reverse("cuentas:registro"))
        self.assertContains(r, "Paso 1 de 3")
        self.assertContains(r, "En el paso 2 nos dices qué haces.")

    def test_taller_pone_zona_y_va_a_los_pedidos(self):
        from directorio.models import Perfil
        u = self._alta("955100001", "taller", "Taller Rosa")
        r = self.client.get(reverse("cuentas:empecemos"))
        self.assertContains(r, "Paso 3 de 3")
        self.assertContains(r, "Tu zona y qué haces")
        self.assertNotContains(r, 'name="nombre"')  # el nombre ya se dio en el paso 2
        # Claude 01-12-2026: texto o foto se exige, así que ninguno de los dos dice «(opcional)»
        self.assertContains(r, "Escribe una línea o sube una foto abajo")
        self.assertNotContains(r, "Qué haces (opcional)")
        r = self.client.post(reverse("cuentas:empecemos"), {})
        self.assertContains(r, "Elige tu distrito para salir en las búsquedas.")
        # Claude 27-11-2026: sin foto ni una línea de lo que hace no podría escribirle a clientes (ficha_completa)
        r = self.client.post(reverse("cuentas:empecemos"), {"zona": self._zona().pk})
        self.assertContains(r, "Escribe una línea de lo que haces o sube una foto")
        r = self.client.post(reverse("cuentas:empecemos"), {"zona": self._zona().pk, "descripcion": "Confeccionamos polos."})
        self.assertEqual(r["Location"], "/avisos/?tipo=taller")
        self.assertEqual(Perfil.objects.get(dueno=u).zona_id, self._zona().pk)

    def test_maquinista_pone_oficio_y_zona(self):
        from directorio.models import Especialidad, Perfil
        esp = Especialidad.objects.filter(activo=True).first() or Especialidad.objects.create(nombre="Recta", slug="recta-alta")
        u = self._alta("955100002", "personal", "Luis")
        r = self.client.post(reverse("cuentas:empecemos"), {"zona": self._zona().pk})
        self.assertContains(r, "Elige tu oficio")
        r = self.client.post(reverse("cuentas:empecemos"), {"zona": self._zona().pk, "especialidad": esp.pk})
        self.assertIn("personal=1", r["Location"])
        self.assertEqual(Perfil.objects.get(dueno=u).especialidad_id, esp.pk)

    def test_cliente_escribe_su_pedido_antes_de_confirmar_y_se_publica_al_confirmar(self):
        from avisos.models import Aviso
        u = self._alta("955100003", "cliente")
        r = self.client.get(reverse("cuentas:empecemos"))
        self.assertContains(r, "¿Qué necesitas confeccionar?")
        self.assertContains(r, "Busco taller para 300 polos")
        self.assertNotContains(r, 'name="pago"')
        r = self.client.post(reverse("cuentas:empecemos"), {"fotos": _foto(), "tipo": "taller", "titulo": "Busco taller para 300 polos",
                                                            "zona": self._zona().pk, "detalle": ""})
        self.assertIn("/cuenta/verificar-celular/", r["Location"])
        aviso = Aviso.objects.get(autor=u)
        self.assertEqual(aviso.estado, Aviso.Estado.ESPERA)
        self.assertNotIn(aviso, Aviso.vigentes())
        self.assertContains(self.client.get(r["Location"]), "Tu aviso ya está guardado.")
        # volver al paso 3 no deja guardar otro aviso gratis
        r2 = self.client.post(reverse("cuentas:empecemos"), {"fotos": _foto(), "titulo": "Otro pedido", "zona": self._zona().pk})
        self.assertIn("/cuenta/verificar-celular/", r2["Location"])
        self.assertEqual(Aviso.objects.filter(autor=u).count(), 1)
        u.celular_verificado = True  # lo confirma el equipo (admin o bot)
        u.save(update_fields=["celular_verificado"])
        aviso.refresh_from_db()
        self.assertEqual(aviso.estado, Aviso.Estado.ACTIVO)
        self.assertIn(aviso, Aviso.vigentes())

    def test_cliente_ya_confirmado_publica_al_toque(self):
        from avisos.models import Aviso
        u = self._alta("955100004", "marca")
        Usuario.objects.filter(pk=u.pk).update(celular_verificado=True)
        r = self.client.post(reverse("cuentas:empecemos"), {"fotos": _foto(), "tipo": "taller", "titulo": "Busco taller para 500 casacas",
                                                            "zona": self._zona().pk})
        self.assertEqual(r["Location"], "/avisos/?mios=1&nuevo=1")
        self.assertEqual(Aviso.objects.get(autor=u).estado, Aviso.Estado.ACTIVO)

    def test_taller_que_busca_personal_escribe_su_aviso(self):
        from avisos.models import Aviso
        u = self._alta("955100005", "taller_personal", "Taller Lucho")
        r = self.client.get(reverse("cuentas:empecemos") + "?que=personal")
        self.assertContains(r, "¿A quién buscas?")
        self.client.post(reverse("cuentas:empecemos"), {"que": "personal", "tipo": "taller", "titulo": "Busco remalladora",
                                                        "zona": self._zona().pk})
        self.assertEqual(Aviso.objects.get(autor=u).tipo, "personal")  # el tipo no se puede cambiar desde el formulario

    def test_lo_hago_despues_deja_recordatorio_en_inicio(self):
        self._alta("955100006", "taller", "Taller Sin Zona")
        self.assertContains(self.client.get(reverse("inicio")), "pon tu zona para salir en las búsquedas")

    def test_sin_paso_2_no_entra_al_paso_3(self):
        u = Usuario.objects.create_user("955100007", "Usuario 007", password="Costura2026")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("cuentas:empecemos"))["Location"], reverse("cuentas:bienvenida"))
    def test_aviso_en_espera_viejo_queda_pausado_y_otro_guardado_no_publica(self):
        from datetime import timedelta

        from django.utils import timezone

        from avisos.models import Aviso
        u = self._alta("955100008", "cliente")
        self.client.post(reverse("cuentas:empecemos"), {"fotos": _foto(), "titulo": "Busco taller para 200 buzos", "zona": self._zona().pk})
        aviso = Aviso.objects.get(autor=u)
        u.nombre = "Ana T."
        u.save(update_fields=["nombre"])  # guardar otro campo no publica nada
        aviso.refresh_from_db()
        self.assertEqual(aviso.estado, Aviso.Estado.ESPERA)
        Aviso.objects.filter(pk=aviso.pk).update(creado=timezone.now() - timedelta(days=10))
        u.celular_verificado = True
        u.save(update_fields=["celular_verificado"])
        aviso.refresh_from_db()
        self.assertEqual(aviso.estado, Aviso.Estado.PAUSADO)  # un pedido de hace 10 días ya no sale como nuevo

    def test_busco_personal_guarda_la_zona_en_su_ficha(self):
        from directorio.models import Perfil
        u = self._alta("955100009", "taller_personal", "Taller Zona")
        self.client.post(reverse("cuentas:empecemos"), {"que": "personal", "titulo": "Busco recubridora", "zona": self._zona().pk})
        self.assertEqual(Perfil.objects.get(dueno=u).zona_id, self._zona().pk)
        self.assertNotContains(self.client.get(reverse("inicio")), "pon tu zona para salir en las búsquedas")

    def test_volver_atras_desde_el_paso_3_sigue_en_el_alta(self):
        self.client.post(reverse("cuentas:registro"), {"celular": "955100010", "clave": "Costura2026x", "acepto": "on"})
        self.client.post(reverse("cuentas:bienvenida"), {"nombre": "Rosa", "rol": "taller"})
        r = self.client.get(reverse("cuentas:bienvenida"))  # tocó «Atrás»
        self.assertContains(r, "Paso 2 de 3")
        r = self.client.post(reverse("cuentas:bienvenida"), {"nombre": "Rosa", "rol": "cliente"})
        self.assertEqual(r["Location"], "/cuenta/empecemos/")
        r = self.client.get(reverse("cuentas:empecemos") + "?despues=1")
        self.assertEqual(r["Location"], reverse("inicio"))
        self.assertNotContains(self.client.get(reverse("cuentas:bienvenida")), "Paso 2 de 3")


class EnlacesAvisosTests(TestCase):
    """Claude 27-11-2026 (Percy: «revisa bien los vínculos»): ningún aviso lleva a una ficha que da 404."""

    def test_aviso_importado_de_ficha_oculta_no_sale(self):
        from avisos.models import Aviso
        from directorio.models import Perfil
        p = Perfil.objects.create(tipo="taller", nombre="Taller Oculto QA", origen="importado", activo=False)
        Aviso.objects.create(tipo="personal", titulo="Busco remallador QA", detalle="x", perfil=p, origen="importado")
        self.assertFalse(Aviso.vigentes().filter(perfil=p).exists())
        self.assertNotContains(self.client.get("/avisos/"), p.get_absolute_url())

    def test_aviso_de_la_ficha_se_ve_ahi_mismo_con_su_publicacion(self):
        """Percy 27-11-2026: tocar el aviso en la ficha abría la lista paginada (otra cosa); ahora se despliega ahí."""
        from avisos.models import Aviso
        from directorio.models import Perfil
        dueno = Usuario.objects.create_user("955100099", "Dueño QA", password="Costura2026")
        p = Perfil.objects.create(tipo="taller", nombre="Taller Aprende QA", dueno=dueno)
        a = Aviso.objects.create(tipo="personal", titulo="Aprende trabajando QA", detalle="Buscamos ayudante, te enseñamos.",
                                 perfil=p, origen="importado", enlace="https://www.facebook.com/groups/1/posts/2/")
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn(f'id="aviso-{a.pk}"', html)
        self.assertIn("Buscamos ayudante, te enseñamos.", html)
        self.assertIn('href="https://www.facebook.com/groups/1/posts/2/"', html)
        self.assertNotIn(f"?tipo=personal#aviso-{a.pk}", html)

    def test_lead_abierto_desde_el_mural_tiene_marco_destacado(self):
        """Percy 27-11-2026: al tocar el aviso del mural debe verse un lead enmarcado, no una fila pobre."""
        from avisos.models import Aviso
        from directorio.models import Perfil
        dueno = Usuario.objects.create_user("955100098", "Dueño Lead", password="Costura2026")
        p = Perfil.objects.create(tipo="taller", nombre="Taller Lead QA", dueno=dueno)
        a = Aviso.objects.create(tipo="personal", titulo="Aprende trabajando lead", detalle="Buscamos ayudante.", perfil=p, origen="importado")
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn(f'id="aviso-{a.pk}"', html)
        self.assertIn("lead-llegada", html)
        self.assertIn("Abriste este aviso desde el mural", html)

        css = (Path(settings.BASE_DIR) / "static/css/chambatex.css").read_text(encoding="utf-8")
        js = (Path(settings.BASE_DIR) / "static/js/chambatex.js").read_text(encoding="utf-8")
        self.assertIn(".lead-abierto-mural .aviso-mini", css)
        self.assertIn('classList.add("lead-abierto-mural")', js)

    def test_cartel_del_mural_lleva_a_su_aviso_y_sin_coma_suelta(self):
        html = self.client.get("/").content.decode()
        if 'class="cartel"' in html:
            self.assertIn('#aviso-', html)
        self.assertNotIn(",</time>", html)

    def test_muestrista_indica_las_prendas_que_domina(self):
        """Percy 27-11-2026: maquinista/muestrista elige prendas en las que es experto, una o más."""
        from directorio.models import Especialidad, Perfil, Prenda
        muestrista = Especialidad.objects.filter(nombre="Muestrista").first() or Especialidad.objects.create(nombre="Muestrista", slug="muestrista-qa")
        jeans = Prenda.objects.filter(activo=True).first() or Prenda.objects.create(nombre="Jeans", slug="jeans-qa")
        polos = Prenda.objects.filter(slug="polos").first() or Prenda.objects.create(nombre="Polos", slug="polos-qa")
        self.assertContains(self.client.get(reverse("cuentas:registro")), "Paso 1 de 3")
        u = AltaTresPasosTests._alta(self, "955100011", "personal", "Rosa Muestras")
        r = self.client.get(reverse("cuentas:empecemos"))
        html = r.content.decode()
        self.assertIn("¿En qué prendas eres experto?", html)
        self.assertIn('class="checks tags-prenda"', html)
        # Claude 27-11-2026: todo a la vista, sin <details>; orden principal → otros oficios → prendas → zona
        self.assertNotIn('<details class="mas-datos"', html)
        orden = [html.index(x) for x in ('name="especialidad"', 'name="otros_oficios"', 'name="prendas"', 'name="zona"')]
        self.assertEqual(orden, sorted(orden))
        self.client.post(reverse("cuentas:empecemos"), {"especialidad": muestrista.pk,
                                                        "prendas": [jeans.pk, polos.pk],
                                                        "zona": AltaTresPasosTests._zona(self).pk})
        p = Perfil.objects.get(dueno=u)
        self.assertEqual(p.especialidad, muestrista)
        self.assertEqual(set(p.prendas.all()), {jeans, polos})
        self.assertContains(self.client.get(p.get_absolute_url()), "Muestrista")

    def test_maquinista_marca_varios_oficios_y_se_busca_por_secundario(self):
        from directorio.models import Especialidad, Perfil
        principal = Especialidad.objects.filter(slug="rectista").first() or Especialidad.objects.create(nombre="Rectista", slug="rectista-qa")
        secundario = Especialidad.objects.filter(slug="remalladora").first() or Especialidad.objects.create(nombre="Remalladora", slug="remalladora-qa")
        u = AltaTresPasosTests._alta(self, "955100012", "personal", "Ana Oficios")
        self.assertContains(self.client.get(reverse("cuentas:empecemos")), "¿Haces otros oficios?")
        self.client.post(reverse("cuentas:empecemos"), {"especialidad": principal.pk,
                                                       "otros_oficios": [principal.pk, secundario.pk],
                                                       "zona": AltaTresPasosTests._zona(self).pk})
        p = Perfil.objects.get(dueno=u)
        self.assertEqual(p.especialidad, principal)
        self.assertEqual(list(p.otros_oficios.all()), [secundario])
        self.assertEqual(p.oficios_texto, "Rectista y Remalladora")
        self.assertContains(self.client.get(p.get_absolute_url()), "Rectista")
        self.assertContains(self.client.get(p.get_absolute_url()), "Remalladora")
        lista = self.client.get(reverse("directorio:explorar", args=["maquinistas"]) + f"?especialidad={secundario.slug}")
        self.assertContains(lista, p.get_absolute_url())
        # council 27-11-2026: el principal guardado sigue en la lista (si lo cambia, puede marcarlo como «otro»)
        from directorio.forms import PerfilForm
        self.assertIn(principal, PerfilForm(instance=p, tipo=p.tipo).fields["otros_oficios"].queryset)
        html = self.client.get(p.get_absolute_url()).content.decode()
        self.assertIn("También hace</dt>", html)  # 07-12-2026: datos en filas (título y valor)
        self.assertIn("<dd>Remalladora</dd>", html)
