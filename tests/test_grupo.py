import json
from datetime import datetime, timedelta, timezone as utc
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.core import signing
from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from avisos import servicios as avisos
from avisos.models import Aviso, Pago, Plan, Suscripcion
from avisos.views import AvisoForm
from chat import grupo, moderador, servicios
from chat.models import Bloqueo, Conversacion, Mensaje, Participante, Propuesta, Reporte
from comunidad.models import Post, Respuesta
from cuentas.models import Usuario
from directorio.models import Perfil, Prenda, Zona
from sitio.models import Configuracion, Novedad, SuscripcionPush


FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class LimpiezaTests(SimpleTestCase):
    def test_numeros(self):
        for telefono in (
            "９８７６５４３２１", "+51 987.654-321", "9_8/7*6·5 4-3.2 1", "98\u200b7654321",
            "nueve ocho siete seis cinco cuatro tres dos uno", "9 ocho 7 seis 5 cuatro tres 2 uno", "nueve 87654321",
            "(01) 456 7890", "01-4567890",
            "51987654321", "0051987654321", "987,654,321", "(987) 654-321", "987 – 654 – 321",
            "987:654:321", "987654321987654321", "nueveochosiete654321",
        ):
            with self.subTest(telefono=telefono):
                self.assertEqual(moderador.limpiar(f"Contacta al {telefono}"), ("Contacta al [número oculto]", {"numero"}))
        for texto in (
            "300 400 500 prendas", "S/ 1,500.00 por 950 prendas", "talla 28 30 32", "de 9 a 10 y 12 a 15",
            "S/ 987,654.00", "900 polos, 200 shorts y 300 casacas", "900, 200 y 300", "9876543210",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(moderador.limpiar(texto), (texto, set()))

    def test_listas_numericas_y_formatos_de_celular(self):
        for texto in ("Precios: 9.50, 10.50, 12", "Lotes 900 1200 50",
                      "S/ 1,200.00 a 1,500.00 semanal", "S/ 50 al día"):
            with self.subTest(texto=texto):
                self.assertEqual(moderador.limpiar(texto), (texto, set()))
                self.assertFalse(moderador.tiene_celular(texto))
        for texto in ("987654321", "987 654 321", "987-654-321", "(987) 654-321",
                      "987,654,321", "9 8 7 6 5 4 3 2 1", "51987654321"):
            with self.subTest(texto=texto):
                self.assertEqual(moderador.limpiar(texto), (moderador.NUMERO_OCULTO, {"numero"}))
                self.assertTrue(moderador.tiene_celular(texto))

    def test_excepcion_de_pregunta_por_frase(self):
        self.assertEqual(moderador.tipo_oferta("¿Qué tal? Vendo remalladora"), Aviso.Tipo.VENTA)
        self.assertEqual(moderador.tipo_oferta("¿Alguien vende hilo? Vendo remalladora"), Aviso.Tipo.VENTA)
        self.assertIsNone(moderador.tipo_oferta("Hola. ¿Dónde se vende hilo?"))

    def test_enlaces(self):
        for enlace in ("https://ejemplo.com", "www.ejemplo.pe", "wa.me/123", "t.me/chat", "a@ejemplo.com",
                       "ejemplo.org", "chambatex.pe.ejemplo.com", "https://chambatex.pe@ejemplo.com",
                       "wa.me/51987654321", "bit.ly/x", "polo.pe", "tienda.com", "www.ejemplo.me", "https://ejemplo.io"):
            with self.subTest(enlace=enlace):
                self.assertEqual(moderador.limpiar(enlace), ("[enlace oculto]", {"enlace"}))
        url = "https://www.chambatex.pe/avisos/"
        self.assertEqual(moderador.limpiar(url), (url, set()))
        for texto in ("Se.me rompio la aguja", "gracias.me avisas", "texto.co", "texto.io", "texto.ly",
                      "texto.app", "texto.dev", "texto.link"):
            with self.subTest(texto=texto):
                self.assertEqual(moderador.limpiar(texto), (texto, set()))

    def test_ofertas_y_preguntas(self):
        for texto, tipo in (
            ("Busco una remallista", "personal"), ("Busco chamba", "trabajo"),
            ("Ofrezco mis servicios de costurera", "trabajo"), ("Busco taller", "taller"),
            ("Remato mi recta", "venta"), ("Necesito comprar una cortadora", "compra"),
            ("Hago estampado", "servicio"), ("Ofrezco bordados", "servicio"),
            ("¿Alguien sabe dónde venden tela?", None), ("¿Dónde consiguen rib?", None),
            ("Necesito ayuda con mi remalladora", None),
            ("Necesito urgente costurera", "personal"), ("Hola necesito 2 costureras", "personal"),
            ("estoy buscando taller", "taller"), ("busco remallador", "personal"), ("se solicita rectista", "personal"),
            ("necesitamos personal", "personal"), ("busco 3 maquinistas", "personal"),
            ("¿Alguien vende hilo?", None), ("Alguien vende hilo?", None),
        ):
            with self.subTest(texto=texto):
                self.assertEqual(moderador.tipo_oferta(texto), tipo)

    def test_dudoso(self):
        for texto in ("Escríbeme al inbox", "Escríbeme al interno", "Háblame al wasap", "Mi número es secreto",
                      "Eres un imbécil", "Paga el uniforme por adelantado", "Depósito para trabajar"):
            self.assertTrue(moderador.dudoso(texto), texto)
        self.assertFalse(moderador.dudoso("¿Cuánto se cobra por el armado?"))

    def test_ia_apagada_por_defecto(self):
        self.assertFalse(settings.MODERADOR_IA)
        with patch("chat.moderador.urlopen") as abrir:
            self.assertIsNone(moderador.consultar_ia(None, "Mi número es"))
            abrir.assert_not_called()


@override_settings(TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", MODERADOR_IA=False)
class GrupoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.conv = grupo.el_grupo()
        cls.autora = Usuario.objects.create_user("900000001", "Autora reservada", celular_verificado=True)
        cls.lector = Usuario.objects.create_user("900000002", "Lector del grupo", celular_verificado=True)
        cls.part = Participante.objects.create(conversacion=cls.conv, usuario=cls.autora, silenciado=True)

    def enviar(self, texto, **campos):
        return self.client.post(reverse("chat:grupo_enviar"), {"texto": texto, **campos}, **FETCH)

    def abrir(self, **consulta):
        return self.client.get(reverse("chat:grupo"), consulta, **FETCH)

    def mensaje(self, texto="Un mensaje del grupo", **kwargs):
        return self.conv.mensajes.create(texto=texto, **kwargs)

    def aviso(self, **datos):
        return Aviso.objects.create(**{
            "autor": self.autora, "tipo": Aviso.Tipo.VENTA, "titulo": "Vendo máquina",
            "vence": timezone.now() + timedelta(days=15), **datos,
        })

    def test_semilla_acceso_invitacion_y_expulsion(self):
        self.assertEqual(self.conv.titulo, "Gamarra al toque")
        self.assertEqual(len(self.conv.preguntas.splitlines()), 10)
        self.assertEqual(Conversacion.objects.filter(tipo=Conversacion.Tipo.GRUPO).count(), 1)
        self.assertContains(self.abrir(), "Estamos empezando con un grupo pequeño")
        token = grupo.enlace_invitacion(self.conv)
        self.assertIn("next=", self.client.get(token)["Location"])
        self.client.force_login(self.lector)
        self.assertRedirects(self.client.get(token), reverse("chat:grupo"), fetch_redirect_response=False)
        p = self.conv.participantes.get(usuario=self.lector)
        self.assertTrue(p.silenciado)
        self.assertNotContains(self.abrir(), "Estamos empezando")
        p.expulsado = True
        p.save(update_fields=["expulsado"])
        self.client.get(token)
        self.assertEqual(self.enviar("Hola").status_code, 403)
        self.assertContains(self.abrir(), "Estamos empezando")
        self.lector.is_staff = True
        self.lector.save(update_fields=["is_staff"])
        self.assertNotContains(self.abrir(), "Estamos empezando")

    def test_invitacion_caducada_o_alterada(self):
        self.client.force_login(self.lector)
        with patch("django.core.signing.time.time", return_value=1):
            token = grupo.enlace_invitacion(self.conv)
        self.assertEqual(self.client.get(token).status_code, 404)
        otro = signing.dumps(self.conv.pk + 1, salt=grupo.SALT_INVITACION)
        self.assertEqual(self.client.get(reverse("chat:grupo_invitacion", args=[otro])).status_code, 404)

    def test_lectura_publica_visibilidad_sondeo_y_tarjetas(self):
        self.conv.publico = True
        self.conv.preguntas = ""
        self.conv.save(update_fields=["publico", "preguntas"])
        self.conv.mensajes.bulk_create([Mensaje(conversacion=self.conv, texto=f"Mensaje {i}") for i in range(55)])
        oculto = self.mensaje("secreto", oculto=True)
        bloqueado = self.mensaje("bloqueado", autor=self.autora)
        tarjeta = self.mensaje("Una tarjeta", tipo=Mensaje.Tipo.AVISO, aviso=self.aviso())
        aviso_oculto = self.mensaje("aviso oculto", tipo=Mensaje.Tipo.AVISO, aviso=self.aviso(estado=Aviso.Estado.OCULTO))
        post = Post.objects.create(autor=self.autora, titulo="post oculto", tipo=Post.Tipo.PREGUNTA, estado=Post.Estado.OCULTO)
        post_oculto = self.mensaje("post oculto", post=post, tipo=Mensaje.Tipo.PREGUNTA)
        sin_cuenta = self.client.get(reverse("chat:grupo"))
        self.assertRedirects(sin_cuenta, f'{reverse("cuentas:entrar")}?next={reverse("chat:grupo")}')
        self.assertEqual(sin_cuenta["X-Robots-Tag"], "noindex")
        self.assertEqual(self.abrir(desde=0).json()["mensajes"], [])
        self.client.force_login(self.lector)
        Bloqueo.objects.create(bloqueador=self.lector, bloqueado=self.autora)
        datos = self.abrir(desde="incorrecto").json()
        self.assertEqual(datos["cuantos"], 50)
        self.assertTrue({oculto.pk, bloqueado.pk, aviso_oculto.pk, post_oculto.pk}.issubset(datos["ocultos"]))
        self.assertEqual([m["id"] for m in self.abrir(desde=0, ver="avisos").json()["mensajes"]], [tarjeta.pk])
        self.assertEqual(self.abrir(desde=tarjeta.pk).json()["mensajes"], [])

    def test_anonimo_y_cita(self):
        post = Post.objects.create(autor=self.autora, titulo="¿Qué aguja uso?", tipo=Post.Tipo.PREGUNTA, anonimo=True)
        grupo.reflejar_post(post)
        pregunta = post.mensajes_grupo.get()
        self.mensaje("Prueba con aguja de punta bola", autor=self.lector, responde_a=pregunta)
        self.client.force_login(self.autora)
        datos = self.abrir(desde=0).json()
        html = "".join(m["html"] for m in datos["mensajes"])
        self.assertIn("Anónimo", html)
        self.assertIn("En respuesta a Anónimo", html)
        self.assertNotIn(self.autora.nombre, html)
        self.assertNotIn(self.autora.celular, html)

    def test_enlaces_de_aviso_por_rol_y_acceso_desde_comunidad(self):
        comunidad = reverse("comunidad:lista")
        self.assertNotContains(self.client.get(comunidad), "Conversar en Gamarra al toque")
        self.conv.publico = True
        self.conv.save(update_fields=["publico"])
        self.assertContains(self.client.get(comunidad), "Conversar en Gamarra al toque")
        for rol, permitidos in (("maquinista", {"trabajo"}),
                                ("taller", {"personal", "taller"}), ("particular", set())):
            with self.subTest(rol=rol):
                self.autora.rol = rol
                self.autora.save(update_fields=["rol"])
                self.client.force_login(self.autora)
                respuesta = self.abrir()
                for tipo in ("trabajo", "personal", "taller"):
                    enlace = f'{reverse("avisos:nuevo")}?tipo={tipo}&amp;grupo=1'
                    if tipo in permitidos:
                        self.assertContains(respuesta, enlace)
                    else:
                        self.assertNotContains(respuesta, enlace)

    def test_tarjetas_con_contacto_proteccion_personal_y_html_escapado(self):
        self.conv.publico = True
        self.conv.save(update_fields=["publico"])
        intruso = '<img src=x onerror="alert(1)">'
        self.mensaje(intruso, autor=self.autora)
        for tipo in (Aviso.Tipo.PERSONAL, Aviso.Tipo.TALLER):
            aviso = self.aviso(tipo=tipo, pago="S/ 50 por turno")
            self.mensaje(aviso.titulo, autor=self.autora, aviso=aviso, tipo=Mensaje.Tipo.AVISO)
        self.client.force_login(self.lector)
        respuesta = self.abrir()
        self.assertContains(respuesta, "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;")
        self.assertNotContains(respuesta, intruso)
        for entrada in self.abrir(desde=0, ver="avisos").json()["mensajes"]:
            aviso = Mensaje.objects.get(pk=entrada["id"]).aviso
            self.assertIn(reverse("chat:iniciar_aviso", args=[aviso.pk]), entrada["html"])
            self.assertIn("Escribirle", entrada["html"])
            self.assertIn(aviso.pago, entrada["html"])
            self.assertEqual("Nunca pagues por una chamba." in entrada["html"], aviso.tipo == Aviso.Tipo.PERSONAL)
        self.client.force_login(self.autora)
        propios = self.abrir(desde=0, ver="avisos").json()["mensajes"]
        self.assertEqual(len(propios), 2)
        for entrada in propios:
            self.assertIn(">Ver aviso</a>", entrada["html"])
            self.assertNotIn("Escribirle", entrada["html"])

    def test_enviar_identidad_longitud_y_tope(self):
        respuesta = self.enviar("Hola")
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn("next=", respuesta.json()["entrar"])
        self.autora.celular_verificado = False
        self.autora.save(update_fields=["celular_verificado"])
        self.client.force_login(self.autora)
        self.assertIn("verificar", self.enviar("Hola").json())
        self.autora.celular_verificado = True
        self.autora.save(update_fields=["celular_verificado"])
        self.assertEqual(self.enviar("a" * 1001).status_code, 400)
        self.assertEqual(self.enviar("   ").status_code, 400)
        for i in range(20):
            self.mensaje(str(i), autor=self.autora)
        self.assertEqual(self.enviar("Hola").status_code, 429)

    def test_numero_sin_falta_y_enlace_con_falta(self):
        self.client.force_login(self.autora)
        datos = self.enviar("Escríbeme al 987654321").json()
        self.assertTrue(datos["ok"])
        self.assertIn("Oculté tu número", datos["moderador"]["texto"])
        self.assertIn("[número oculto]", Mensaje.objects.get(pk=datos["id"]).texto)
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 0)
        self.assertFalse(self.enviar("987654321").json()["ok"])
        datos = self.enviar("Mira esta web https://ejemplo.com").json()
        self.assertTrue(datos["ok"])
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 1)
        self.assertEqual(Mensaje.objects.get(pk=datos["id"]).texto, "Mira esta web [enlace oculto]")

    def test_frases_con_punto_no_suman_faltas(self):
        self.client.force_login(self.autora)
        for texto in ("Se.me rompio la aguja", "gracias.me avisas"):
            datos = self.enviar(texto).json()
            self.assertTrue(datos["ok"])
            self.assertEqual(Mensaje.objects.get(pk=datos["id"]).texto, texto)
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 0)

    def test_repetido_sanciones_y_reinicio(self):
        corto = "Un texto único bastante largo"
        largo = "Este mensaje se repite en el grupo con más de cuarenta caracteres"
        self.mensaje(corto, autor=self.autora, creado=timezone.now() - timedelta(minutes=11))
        self.mensaje(largo, autor=self.lector)
        self.assertFalse(moderador.repetido(self.conv, self.lector, corto.upper()))
        self.assertFalse(moderador.repetido(self.conv, self.lector, corto))
        self.assertTrue(moderador.repetido(self.conv, self.autora, corto.upper()))
        self.assertTrue(moderador.repetido(self.conv, self.autora, largo))
        self.client.force_login(self.autora)
        for _ in range(3):
            self.assertFalse(self.enviar(corto).json()["ok"])
        r = self.enviar("Un mensaje nuevo")
        self.assertEqual(r.status_code, 403)
        self.assertIn("Podrás volver", r.json()["errores"][0])
        with patch("chat.moderador.avisar_telegram") as avisar, self.captureOnCommitCallbacks(execute=True):
            moderador.sancionar(self.part, "estafa")
        avisar.assert_called_once()
        self.assertIn("/participante/", avisar.call_args.kwargs["boton"][1])
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 4)
        self.assertFalse(self.part.expulsado)
        self.part.falta_en = timezone.now() - timedelta(days=31)
        self.part.save(update_fields=["falta_en"])
        moderador.sancionar(self.part, "enlace")
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 1)

    @override_settings(MODERADOR_IA=True, GEMINI_API_KEY="clave-sintetica", MODERADOR_IA_TOPE=2)
    def test_ia_falla_y_respeta_tope(self):
        self.client.force_login(self.autora)
        with patch("chat.moderador.urlopen", side_effect=OSError) as abrir:
            self.assertTrue(self.enviar("Escríbeme al inbox: 987654321").json()["ok"])
            peticion = abrir.call_args.args[0]
            self.assertEqual(abrir.call_args.kwargs["timeout"], 6)
            self.assertNotIn("clave-sintetica", peticion.full_url)
            self.assertNotIn(b"987654321", peticion.data)
            self.assertIsNone(moderador.consultar_ia(self.conv, "Un texto"))
            self.assertIsNone(moderador.consultar_ia(self.conv, "Otro texto"))
            self.assertEqual(abrir.call_count, 2)
            Conversacion.objects.filter(pk=self.conv.pk).update(ia_mes="2000-01", ia_usos=100)
            moderador.consultar_ia(self.conv, "Cambio de mes")
        self.conv.refresh_from_db()
        self.assertEqual(self.conv.ia_usos, 1)

    def test_ia_oculta_contacto_y_estafa(self):
        self.client.force_login(self.autora)
        for motivo in ("contacto", "estafa"):
            with patch("chat.moderador.consultar_ia", return_value={"accion": "ocultar", "motivo": motivo}):
                self.assertFalse(self.enviar("Paga inscripción y háblame al inbox").json()["ok"])
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 1)

    def test_oferta_semanal_y_tipo_segun_rol(self):
        self.client.force_login(self.autora)
        datos = self.enviar("Busco chamba para la próxima semana").json()
        self.assertTrue(datos["ok"])
        self.assertIsNone(self.client.session[grupo.BORRADOR]["tipo"])
        segunda = self.enviar("Busco personal con experiencia en polos").json()
        self.assertFalse(segunda["ok"])
        self.assertIn("tipo=personal", segunda["moderador"]["acciones"][0]["url"])
        self.assertEqual(set(segunda["moderador"]), {"acciones"})
        primera = self.conv.mensajes.get(autor=self.autora)
        fecha = timezone.localtime(primera.creado + timedelta(days=7), grupo.LIMA)
        self.assertEqual(segunda["errores"], [
            f"No se envió. Ya pusiste tu oferta de esta semana; puedes poner otra el {fecha:%d/%m}. "
            "Publícala como aviso y sale ahora.",
        ])
        self.assertEqual(self.client.session[grupo.BORRADOR]["tipo"], Aviso.Tipo.PERSONAL)
        self.conv.mensajes.filter(autor=self.autora).update(creado=timezone.now() - timedelta(days=7, minutes=1))
        self.aviso()
        self.assertIn("Mira los planes", self.enviar("Vendo una recta industrial").json()["moderador"]["texto"])

    def test_borrador_precarga_publica_y_vence(self):
        self.client.force_login(self.autora)
        self.enviar("Busco personal para confeccionar una muestra")
        url = reverse("avisos:nuevo")
        formulario = self.client.get(url, {"grupo": 1}).context["form"]
        self.assertEqual(formulario["tipo"].value(), Aviso.Tipo.PERSONAL)
        self.assertIn("confeccionar", formulario["detalle"].value())
        zona = Zona.objects.create(nombre="Distrito de prueba", slug="distrito-de-prueba")
        respuesta = self.client.post(url, {"tipo": "personal", "zona": zona.pk, "titulo": formulario["titulo"].value(),
                                           "detalle": formulario["detalle"].value()})
        self.assertEqual(respuesta.status_code, 302, respuesta.context["form"].errors if respuesta.context else "")
        self.assertTrue(Aviso.objects.get(autor=self.autora).desde_grupo)
        self.assertNotIn(grupo.BORRADOR, self.client.session)
        sesion = self.client.session
        sesion[grupo.BORRADOR] = {"texto": "borrador", "tipo": "taller", "en": timezone.now().timestamp() - 3601}
        self.assertIsNone(grupo.borrador_vigente(sesion))

    def test_borrador_publicado_en_lote(self):
        self.client.force_login(self.autora)
        self.enviar("Busco personal para confeccionar prendas")
        plan = Plan.objects.create(codigo="paquete-prueba", nombre="Paquete", precio=10, avisos=2)
        Suscripcion.objects.create(usuario=self.autora, plan=plan, avisos_restantes=2)
        zona = Zona.objects.create(nombre="Distrito de prueba")
        prendas = [Prenda.objects.create(nombre=nombre) for nombre in ("Prenda A", "Prenda B")]
        respuesta = self.client.post(reverse("avisos:nuevo"), {
            "tipo": "personal", "titulo": "Busco personal", "detalle": "Para confección de prendas",
            "zona": zona.pk, "prendas": [p.pk for p in prendas],
        })
        self.assertEqual(respuesta.status_code, 302, respuesta.context["form"].errors if respuesta.context else "")
        self.assertEqual(Aviso.objects.filter(autor=self.autora, desde_grupo=True).count(), 2)
        self.assertEqual(self.conv.mensajes.filter(tipo=Mensaje.Tipo.AVISO).count(), 1)
        self.assertNotIn(grupo.BORRADOR, self.client.session)

    def test_publicar_desde_enlace_del_grupo_sin_borrador(self):
        self.client.force_login(self.autora)
        zona = Zona.objects.create(nombre="Distrito de prueba")
        url = reverse("avisos:nuevo") + "?tipo=personal&grupo=1"
        self.assertNotIn(grupo.BORRADOR, self.client.session)
        respuesta = self.client.post(url, {"tipo": "personal", "titulo": "Busco personal", "detalle": "Para confección",
                                           "zona": zona.pk})
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(Aviso.objects.get(autor=self.autora).desde_grupo)

    def test_pregunta_del_dia_rota_y_no_duplica(self):
        self.client.force_login(self.autora)
        for fecha, n in ((datetime(2026, 12, 24, 16, 59, tzinfo=utc.utc), 0),
                         (datetime(2026, 12, 24, 17, tzinfo=utc.utc), 1),
                         (datetime(2026, 12, 25, 17, tzinfo=utc.utc), 2)):
            with patch("django.utils.timezone.now", return_value=fecha):
                self.abrir()
                self.abrir()
            preguntas = self.conv.mensajes.filter(tipo=Mensaje.Tipo.SISTEMA)
            self.assertEqual(preguntas.count(), n)
            if n:
                self.assertEqual(preguntas.last().texto, self.conv.preguntas.splitlines()[n - 1])
                self.assertIsNone(preguntas.last().autor_id)

    def test_reportes_requieren_tres_cuentas_antiguas(self):
        self.conv.publico = True
        self.conv.save(update_fields=["publico"])
        msg = self.mensaje(autor=self.autora)
        url = reverse("chat:grupo_reportar", args=[msg.pk])
        self.client.force_login(self.autora)
        self.assertEqual(self.client.post(url).status_code, 400)
        cuentas = [Usuario.objects.create_user(f"90000001{i}", f"Reportante {i}", celular_verificado=True)
                   for i in range(3)]
        for cuenta in cuentas:
            self.client.force_login(cuenta)
            for _ in range(2):
                self.assertTrue(self.client.post(url).json()["ok"])
        self.assertEqual(Reporte.objects.count(), 3)
        msg.refresh_from_db()
        self.assertFalse(msg.oculto)
        Usuario.objects.filter(pk__in=[u.pk for u in cuentas]).update(creado=timezone.now() - timedelta(days=8))
        with patch("chat.grupo.avisar_telegram") as avisar, self.captureOnCommitCallbacks(execute=True):
            self.client.post(url)
        msg.refresh_from_db()
        self.assertTrue(msg.oculto)
        avisar.assert_called_once()

    def test_fallo_del_grupo_no_rompe_comunidad(self):
        with patch("chat.grupo.moderador.limpiar", side_effect=RuntimeError), self.assertLogs("chat.grupo", "ERROR"):
            post = Post.objects.create(autor=self.autora, tipo="pregunta", titulo="¿Qué hilo uso?", cuerpo="Para lycra")
            grupo.reflejar_post(post)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())
        self.assertFalse(self.conv.mensajes.filter(post=post).exists())

    def test_comunidad_bidireccional_y_borrado(self):
        self.conv.publico = True
        self.conv.save(update_fields=["publico"])
        self.client.force_login(self.autora)
        self.client.post(reverse("comunidad:nuevo"), {"tipo": "pregunta", "titulo": "¿Qué aguja uso?", "cuerpo": "Una aguja fina"})
        post = Post.objects.get(autor=self.autora)
        citado = post.mensajes_grupo.get()
        self.assertContains(self.abrir(), "data-respuesta-publica hidden")
        self.assertIn("data-respuesta-publica", self.abrir(desde=0).json()["mensajes"][0]["html"])
        grupo.reflejar_post(post)
        self.assertEqual(post.mensajes_grupo.count(), 1)
        self.client.post(reverse("comunidad:detalle", args=[post.pk]), {"texto": "Vemos en 987654321"})
        espejo = Respuesta.objects.get(post=post).mensaje_grupo
        self.assertEqual(espejo.responde_a_id, citado.pk)
        self.assertIn("[número oculto]", espejo.texto)
        msg = Mensaje.objects.get(pk=self.enviar("Usa aguja de punta bola", responde_a=citado.pk).json()["id"])
        self.assertEqual(msg.respuesta.post_id, post.pk)
        self.assertEqual(Respuesta.objects.count(), 2)
        post.refresh_from_db()
        self.assertEqual(post.num_respuestas, 2)
        url = reverse("chat:grupo_borrar", args=[msg.pk])
        for _ in range(2):
            self.assertTrue(self.client.post(url).json()["ok"])
        post.refresh_from_db()
        msg.refresh_from_db()
        self.assertTrue(msg.oculto)
        self.assertEqual(post.num_respuestas, 1)
        self.assertEqual(msg.respuesta.estado, Post.Estado.OCULTO)

    def test_respuesta_en_grupo_cerrado_queda_en_el_grupo(self):
        self.client.force_login(self.autora)
        post = Post.objects.create(autor=self.lector, tipo=Post.Tipo.PREGUNTA, titulo="¿Qué aguja uso?")
        grupo.reflejar_post(post)
        tarjeta = post.mensajes_grupo.get()
        self.assertNotContains(self.abrir(), "data-respuesta-publica hidden")
        datos = self.enviar("Usa una aguja fina", responde_a=tarjeta.pk).json()
        mensaje = self.conv.mensajes.get(pk=datos["id"])
        self.assertEqual(mensaje.responde_a, tarjeta)
        self.assertIsNone(mensaje.respuesta_id)
        self.assertFalse(Respuesta.objects.filter(post=post).exists())
        post.refresh_from_db()
        self.assertEqual(post.num_respuestas, 0)

    def test_bloqueos_no_identifican_ni_ocultan_anonimos(self):
        self.conv.publico = True
        self.conv.save(update_fields=["publico"])
        ficha = Perfil.objects.create(dueno=self.autora, tipo="taller", nombre="Ficha reservada", activo=True)
        post = Post.objects.create(autor=self.autora, tipo=Post.Tipo.PREGUNTA, titulo="¿Qué aguja uso?", anonimo=True)
        grupo.reflejar_post(post)
        tarjeta = post.mensajes_grupo.get()
        normal = self.mensaje("Mensaje vinculado", autor=self.autora)
        self.mensaje("Con punta de bola", autor=self.lector, responde_a=tarjeta)
        self.client.force_login(self.lector)
        Bloqueo.objects.create(bloqueador=self.lector, bloqueado=self.autora)
        datos = self.abrir(desde=0).json()
        self.assertIn(normal.pk, datos["ocultos"])
        self.assertNotIn(tarjeta.pk, datos["ocultos"])
        anonima = next(m["html"] for m in datos["mensajes"] if m["id"] == tarjeta.pk)
        self.assertIn("Anónimo", anonima)
        secretos = (self.autora.nombre, ficha.nombre, ficha.get_absolute_url(),
                    reverse("comunidad:detalle", args=[post.pk]), "data-borrar")
        for secreto in secretos:
            self.assertNotIn(secreto, anonima)
        self.assertContains(self.abrir(), "En respuesta a Anónimo")
        self.assertNotContains(self.abrir(), "Mensaje vinculado")
        Bloqueo.objects.filter(bloqueador=self.lector).delete()
        Bloqueo.objects.create(bloqueador=self.autora, bloqueado=self.lector)
        reverso = self.abrir(desde=0).json()
        anonima_reverso = next(m["html"] for m in reverso["mensajes"] if m["id"] == tarjeta.pk)
        self.assertIn("Anónimo", anonima_reverso)
        for secreto in secretos:
            self.assertNotIn(secreto, anonima_reverso)

    def test_pago_se_valida_y_avisos_guardados_se_limpian(self):
        for pago in ("S/ 1,200.00 a 1,500.00 semanal", "S/ 50 al día", "Coordina al 987 654 321"):
            with self.subTest(pago=pago):
                form = AvisoForm(data={"pago": pago})
                errores = form.errors.as_data()
                if "Coordina" in pago:
                    self.assertEqual(errores["pago"][0].code, "celular")
                else:
                    self.assertNotIn("pago", errores)
                    self.assertEqual(form.cleaned_data["pago"], pago)
        aviso = self.aviso(titulo="Busco personal 987654321", pago="Coordina al (987) 654-321")
        self.mensaje(aviso.titulo, autor=self.autora, tipo=Mensaje.Tipo.AVISO, aviso=aviso)
        self.client.force_login(self.autora)
        html = self.abrir(desde=0, ver="avisos").json()["mensajes"][0]["html"]
        self.assertEqual(html.count("[número oculto]"), 3)
        self.assertNotIn("987654321", html)
        self.assertNotIn("(987) 654-321", html)
        self.assertNotIn("data-responder", html)

    def test_reintento_limpio_reusa_id_antes_de_los_limites(self):
        self.client.force_login(self.autora)
        primero = self.enviar("Vendo mi remalladora al 987654321").json()
        self.assertTrue(primero["ok"])
        for i in range(19):
            self.mensaje(str(i), autor=self.autora)
        self.part.silenciado_hasta = timezone.now() + timedelta(hours=1)
        self.part.save(update_fields=["silenciado_hasta"])
        segundo = self.enviar("Vendo mi remalladora al 987-654-321").json()
        self.assertEqual(segundo, {"ok": True, "id": primero["id"]})
        self.assertEqual(self.conv.mensajes.filter(autor=self.autora).count(), 20)
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 0)

    def test_mensaje_corto_igual_al_de_otra_persona_se_publica(self):
        self.mensaje("Gracias", autor=self.lector)
        self.client.force_login(self.autora)
        self.assertTrue(self.enviar("Gracias").json()["ok"])
        self.assertEqual(self.conv.mensajes.filter(autor=self.autora, texto="Gracias").count(), 1)

    def test_duplicado_ajeno_sin_falta_y_borrado_se_puede_repetir(self):
        texto = "Prueba con una aguja de punta de bola para no saltar puntadas"
        anterior = self.mensaje(texto, autor=self.lector)
        self.client.force_login(self.autora)
        datos = self.enviar(texto).json()
        self.assertFalse(datos["ok"])
        self.assertNotIn("moderador", datos)
        self.part.refresh_from_db()
        self.assertEqual(self.part.faltas, 0)
        anterior.oculto = True
        anterior.save(update_fields=["oculto"])
        propio = self.mensaje(texto, autor=self.autora, oculto=True)
        nuevo = self.enviar(texto).json()
        self.assertTrue(nuevo["ok"])
        self.assertNotEqual(nuevo["id"], propio.pk)

    def test_reflejos_exigen_celular_sin_sancion_y_sin_oferta(self):
        pregunta = Post.objects.create(autor=self.autora, tipo=Post.Tipo.PREGUNTA, titulo="¿Qué aguja uso?")
        grupo.reflejar_post(pregunta)
        self.assertTrue(pregunta.mensajes_grupo.exists())
        participante = Participante.objects.create(conversacion=self.conv, usuario=self.lector)
        for verificado, expulsado, pausa, texto, visible in (
            (False, False, None, "Usa aguja fina", False),
            (True, True, None, "Usa aguja fina", False),
            (True, False, timedelta(hours=1), "Usa aguja fina", False),
            (True, False, None, "¿Qué tal? Vendo remalladora", False),
            (True, False, -timedelta(hours=1), "Usa aguja fina", True),
        ):
            with self.subTest(verificado=verificado, expulsado=expulsado, pausa=pausa, texto=texto):
                self.lector.celular_verificado = verificado
                self.lector.save(update_fields=["celular_verificado"])
                participante.expulsado = expulsado
                participante.silenciado_hasta = timezone.now() + pausa if pausa else None
                participante.save(update_fields=["expulsado", "silenciado_hasta"])
                post = Post.objects.create(autor=self.lector, tipo=Post.Tipo.RECOMENDACION, titulo=texto)
                respuesta = Respuesta.objects.create(autor=self.lector, post=pregunta, texto=texto)
                grupo.reflejar_post(post)
                grupo.reflejar_respuesta(respuesta)
                self.assertEqual(post.mensajes_grupo.exists(), visible)
                self.assertEqual(Mensaje.objects.filter(respuesta=respuesta).exists(), visible)
                self.assertTrue(Post.objects.filter(pk=post.pk, estado=Post.Estado.PUBLICADO).exists())
                self.assertTrue(Respuesta.objects.filter(pk=respuesta.pk, estado=Post.Estado.PUBLICADO).exists())

    def test_borrar_propio_en_grupo_cerrado_aun_con_sancion(self):
        self.client.force_login(self.autora)
        ajeno = self.mensaje(autor=self.lector)
        for expulsado, pausa in ((True, None), (False, timezone.now() + timedelta(hours=1))):
            with self.subTest(expulsado=expulsado):
                self.part.expulsado = expulsado
                self.part.silenciado_hasta = pausa
                self.part.save(update_fields=["expulsado", "silenciado_hasta"])
                propio = self.mensaje(autor=self.autora)
                self.assertEqual(self.client.post(reverse("chat:grupo_borrar", args=[ajeno.pk])).status_code, 404)
                self.assertTrue(self.client.post(reverse("chat:grupo_borrar", args=[propio.pk])).json()["ok"])
                propio.refresh_from_db()
                self.assertTrue(propio.oculto)

    def test_eliminar_cuenta_vacia_solo_mensajes_propios_del_grupo(self):
        propio = self.mensaje("Texto que se borra", autor=self.autora)
        ajeno = self.mensaje("Texto que sigue visible", autor=self.lector, responde_a=propio)
        directa = Conversacion.objects.create(tipo=Conversacion.Tipo.DIRECTA)
        privado = directa.mensajes.create(autor=self.autora, texto="Texto directo")
        self.client.force_login(self.autora)
        self.assertRedirects(self.client.post(reverse("cuentas:eliminar"), {"confirmar": "ELIMINAR"}), "/",
                             fetch_redirect_response=False)
        propio.refresh_from_db()
        ajeno.refresh_from_db()
        privado.refresh_from_db()
        self.assertEqual(propio.texto, "")
        self.assertTrue(propio.oculto)
        self.assertFalse(ajeno.oculto)
        self.assertEqual(privado.texto, "Texto directo")
        self.assertFalse(privado.oculto)

    def test_sondeo_consultas_constantes_y_marca_solo_si_hay_nuevos(self):
        self.client.force_login(self.autora)
        self.conv.preguntas = ""
        self.conv.save(update_fields=["preguntas"])
        Configuracion.actual()
        ultimo = self.mensaje(autor=self.lector)
        with CaptureQueriesContext(connection) as consultas_uno:
            uno = self.abrir(desde=0).json()
        self.assertEqual(uno["cuantos"], 1)
        self.part.refresh_from_db()
        self.assertEqual(self.part.ultimo_leido, ultimo.creado)
        for i in range(10):
            self.mensaje(f"Nuevo {i}", autor=self.lector)
        with patch("resenas.servicios.pendientes_de") as pendientes, self.assertNumQueries(len(consultas_uno)):
            varios = self.abrir(desde=ultimo.pk).json()
        pendientes.assert_not_called()
        self.assertEqual(varios["cuantos"], 10)
        self.part.refresh_from_db()
        leido = self.part.ultimo_leido
        with CaptureQueriesContext(connection) as consultas:
            self.assertEqual(self.abrir(desde=varios["mensajes"][-1]["id"]).json()["cuantos"], 0)
        self.assertFalse(any(q["sql"].lstrip().upper().startswith("UPDATE") for q in consultas))
        self.part.refresh_from_db()
        self.assertEqual(self.part.ultimo_leido, leido)

    def test_anunciar_lotes_captados_y_tope(self):
        lote = uuid4()
        a = self.aviso(lote_id=lote)
        for aviso in (a, a, self.aviso(lote_id=lote), self.aviso(autor=None),
                      self.aviso(origen=Aviso.Origen.IMPORTADO), self.aviso(estado=Aviso.Estado.PAUSADO)):
            grupo.anunciar(aviso)
        self.assertEqual(self.conv.mensajes.count(), 1)
        for _ in range(3):
            grupo.anunciar(self.aviso())
        self.assertEqual(self.conv.mensajes.count(), 3)

    def test_push_de_respuestas_respeta_horario_y_espera(self):
        ahora = datetime(2026, 12, 24, 22, tzinfo=utc.utc)
        self.part.creado = ahora - timedelta(hours=3)
        self.part.save(update_fields=["creado"])
        pregunta = self.mensaje(autor=self.autora, creado=ahora - timedelta(hours=2))
        self.mensaje(autor=self.lector, responde_a=pregunta, creado=ahora - timedelta(hours=1))
        SuscripcionPush.objects.create(usuario=self.autora, endpoint="https://example.test/push", p256dh="prueba", auth="prueba")
        ruta = "sitio.management.commands.novedades"
        with (patch(f"{ruta}._webpush"), patch(f"{ruta}.mandar", return_value=True) as mandar,
              patch("sitio.whatsapp.listo", return_value=False),
              patch("sitio.novedades.secciones", return_value=[{"n": 1, "clave": "avisos"}])):
            with patch("django.utils.timezone.now", return_value=ahora + timedelta(hours=5)):
                call_command("novedades", "enviar", stdout=StringIO())
            mandar.assert_not_called()
            with patch("django.utils.timezone.now", return_value=ahora):
                call_command("novedades", "enviar", stdout=StringIO())
                call_command("novedades", "enviar", stdout=StringIO())
            mandar.assert_called_once()
            self.assertEqual(mandar.call_args.args[1]["title"], "Te respondieron en ChambaTex")
            self.assertEqual(mandar.call_args.args[1]["url"], reverse("chat:grupo"))
        self.assertEqual(Novedad.objects.get(usuario=self.autora).avisado_en, ahora)

    def test_anuncio_publicacion_en_espera_y_fallo_aislado(self):
        esperando = self.aviso(estado=Aviso.Estado.ESPERA)
        self.assertEqual(avisos.publicar_en_espera(self.autora), 1)
        self.assertTrue(self.conv.mensajes.filter(aviso=esperando).exists())
        with patch("chat.grupo.anunciar", side_effect=RuntimeError), self.assertLogs("avisos.servicios", level="ERROR"):
            aviso = avisos.publicar(self.lector, tipo="taller", titulo="Busco taller")
        self.assertTrue(Aviso.objects.filter(pk=aviso.pk).exists())

    def test_bypass_por_rutas_directas(self):
        self.client.force_login(self.autora)
        msg = self.mensaje(autor=self.lector, adjunto="ruta-privada.pdf")
        prop = Propuesta.objects.create(conversacion=self.conv, autor=self.lector, que="Propuesta")
        for ruta, pk, metodo in (
            ("detalle", self.conv.pk, "get"), ("enviar", self.conv.pk, "post"),
            ("proponer", self.conv.pk, "post"), ("compartir_whatsapp", self.conv.pk, "post"),
            ("abrir_whatsapp", self.conv.pk, "get"), ("responder", prop.pk, "post"),
            ("reportar", msg.pk, "post"), ("adjunto", msg.pk, "get"),
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(getattr(self.client, metodo)(reverse(f"chat:{ruta}", args=[pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("chat:realtime_token"), {"conv": self.conv.pk}).status_code, 404)
        self.assertFalse(servicios.conversaciones_de(self.autora).exists())

    def test_sin_leer_campana_y_bandeja(self):
        self.client.force_login(self.autora)
        fecha = timezone.now()
        propio = self.mensaje(autor=self.autora, creado=fecha)
        general = self.mensaje(autor=self.lector, creado=fecha + timedelta(seconds=1))
        respuesta = self.mensaje(autor=self.lector, responde_a=propio, creado=fecha + timedelta(seconds=2))
        self.mensaje(autor=self.lector, responde_a=propio, oculto=True)
        self.assertEqual(list(servicios.nuevos_del_grupo(self.autora).values_list("pk", flat=True)), [respuesta.pk])
        self.assertEqual(servicios.sin_leer_total(self.autora), 1)
        self.assertFalse(self.client.post(reverse("chat:grupo_campana")).json()["silenciado"])
        self.assertEqual(set(servicios.nuevos_del_grupo(self.autora).values_list("pk", flat=True)), {general.pk, respuesta.pk})
        recibida = self.client.get(reverse("chat:bandeja"))
        bandeja = recibida.context["grupo"]
        self.assertEqual(bandeja["ultimo"], respuesta)
        self.assertEqual(bandeja["sin_leer"], 2)
        self.assertContains(recibida, "Gamarra al toque")
        self.assertContains(recibida, "Pregunta, busca chamba o encuentra taller")
        self.assertContains(recibida, f'href="{reverse("chat:grupo")}"')
        self.assertContains(recibida, 'aria-label="2 sin leer"')
        self.conv.mensajes.filter(pk__in=[general.pk, respuesta.pk]).update(creado=timezone.now())
        self.abrir()
        self.assertEqual(servicios.sin_leer_total(self.autora), 0)

    def test_medir_grupo(self):
        p = self.mensaje(autor=self.autora, tipo=Mensaje.Tipo.PREGUNTA, creado=timezone.now() - timedelta(days=2))
        self.mensaje(autor=self.lector, responde_a=p, creado=p.creado + timedelta(hours=1))
        self.mensaje(autor=self.autora)
        conv, _, _ = servicios.obtener_o_crear_directa(self.autora, self.lector)
        conv.mensajes.create(autor=self.lector, texto="Mi celular es 987654321")
        conv.mensajes.create(autor=self.lector, texto="Mi fijo es (01) 1234567")
        self.aviso(desde_grupo=True)
        plan = Plan.objects.create(codigo="pago-prueba", nombre="Plan", precio=10)
        Pago.objects.create(usuario=self.autora, plan=plan, monto=10, estado=Pago.Estado.APROBADO,
                            revisado_en=timezone.now())
        salida = StringIO()
        call_command("medir_grupo", dias=30, stdout=salida)
        datos = json.loads(salida.getvalue())
        self.assertEqual(datos["mensajes"], 3)
        self.assertEqual(datos["personas"], 2)
        self.assertEqual(datos["personas_en_dos_dias"], 1)
        self.assertEqual(datos["porcentaje_respondidas_en_24h"], 100)
        self.assertEqual(datos["avisos_desde_grupo"], 1)
        self.assertEqual(datos["pagos_aprobados"], 1)
        self.assertEqual(datos["chats_directos_nuevos"], 1)
        self.assertEqual(datos["mensajes_privados_con_celular"], 1)


@override_settings(TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", MODERADOR_IA=False)
class GrupoTransaccionTests(TransactionTestCase):
    def test_consulta_ia_fuera_de_atomic_y_revisa_limites_despues(self):
        conv = grupo._grupos().first() or Conversacion.objects.create(tipo=Conversacion.Tipo.GRUPO)
        usuario = Usuario.objects.create_user("900000001", "Persona de prueba", celular_verificado=True)
        participante = Participante.objects.create(conversacion=conv, usuario=usuario)
        self.client.force_login(usuario)

        def consultar(conversacion, texto):
            self.assertEqual(conversacion, conv)
            self.assertFalse(connection.in_atomic_block)
            participante.expulsado = True
            participante.save(update_fields=["expulsado"])

        url = reverse("chat:grupo_enviar")
        with patch("chat.moderador.consultar_ia", side_effect=consultar) as consulta:
            self.assertEqual(self.client.post(url, {"texto": "Escríbeme al inbox"}).status_code, 403)
            self.assertFalse(conv.mensajes.exists())
            self.assertEqual(self.client.post(url, {"texto": "Escríbeme al inbox"}).status_code, 403)
            consulta.assert_called_once()
