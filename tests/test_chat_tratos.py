"""Chat Fase A+B (Percy 25-11-2026): Mensajes visible con no leídos, botón en la ficha con dueño, preguntas rápidas,
propuesta → trato cerrado, WhatsApp solo si los dos aceptan y reseña «con trato»."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from avisos import servicios as avisos_srv
from avisos.models import Aviso
from chat import servicios
from chat.models import Mensaje, Propuesta
from chat.servicios import obtener_o_crear_directa, sin_leer_total
from cuentas.models import Usuario
from directorio.models import Perfil
from resenas.models import Resena

FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class ChatTratosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.marca = Usuario.objects.create_user("955000171", "Marca Sol", rol="cliente", celular_verificado=True)
        self.taller = Usuario.objects.create_user("955000172", "Taller Luz", rol="taller", celular_verificado=True)
        self.ficha = Perfil.objects.create(tipo="taller", nombre="Confecciones Luz", dueno=self.taller, da_servicio=True)
        # 03-12-2026: cerrar un trato pide la ficha verificada (ver tests/test_verificacion.py)
        from directorio.models import Verificacion
        from directorio.verificacion import aprobar
        aprobar(Verificacion.objects.create(perfil=self.ficha))
        self.aviso = avisos_srv.publicar(self.marca, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Jersey.")
        self.conv, _, _ = obtener_o_crear_directa(self.taller, self.marca, aviso=self.aviso)

    def _proponer(self, quien=None, **extra):
        self.client.force_login(quien or self.taller)
        datos = {"que": "300 polos jersey", "cantidad": "300", "precio_unitario": "8.50",
                 "fecha_entrega": (timezone.localdate() + timedelta(days=10)).isoformat(), "adelanto": "500", **extra}
        return self.client.post(reverse("chat:proponer", args=[self.conv.pk]), datos)

    # Fase A
    def test_ficha_con_dueno_muestra_boton_de_chat(self):
        self.client.force_login(self.marca)
        html = self.client.get(self.ficha.get_absolute_url()).content.decode()
        self.assertIn(reverse("chat:iniciar_perfil", args=[self.ficha.pk]), html)
        self.assertIn("Mensaje en ChambaTex", html)

    def test_ficha_sin_dueno_no_tiene_chat(self):
        sin = Perfil.objects.create(tipo="taller", nombre="Importado", origen="importado", da_servicio=True)
        self.client.force_login(self.marca)
        html = self.client.get(sin.get_absolute_url()).content.decode()
        self.assertNotIn(reverse("chat:iniciar_perfil", args=[sin.pk]), html)

    def test_contador_de_no_leidos_en_la_cabecera(self):
        Mensaje.objects.create(conversacion=self.conv, autor=self.taller, texto="Hola, hago polos")
        self.assertEqual(sin_leer_total(self.marca), 1)
        self.assertEqual(sin_leer_total(self.taller), 0)  # lo propio no cuenta
        self.client.force_login(self.marca)
        html = self.client.get("/avisos/").content.decode()
        self.assertIn('class="contador"', html)
        self.client.get(reverse("chat:detalle", args=[self.conv.pk]))  # al abrirla se marca leída
        self.assertEqual(sin_leer_total(self.marca), 0)

    def test_preguntas_rapidas_segun_aviso_y_rol(self):
        self.client.force_login(self.taller)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("¿Para qué fecha lo necesitas?", html)
        self.assertIn("Busco taller para 300 polos", html)  # tarjeta del aviso arriba
        self.client.force_login(self.marca)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("¿Cuánto me cobrarías por prenda?", html)

    # Fase B
    def test_propuesta_calcula_total_y_se_acepta(self):
        r = self._proponer()
        self.assertEqual(r.status_code, 302)
        prop = Propuesta.objects.get()
        self.assertEqual(str(prop.total), "2550.00")
        self.assertEqual(prop.estado, Propuesta.Estado.PENDIENTE)
        # quien propone no puede aceptarse a sí mismo
        self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "aceptar"})
        prop.refresh_from_db(); self.assertEqual(prop.estado, Propuesta.Estado.PENDIENTE)
        self.client.force_login(self.marca)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("S/ 2,550.00", html)
        self.assertIn('value="aceptar"', html)
        self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "aceptar"})
        prop.refresh_from_db()
        self.assertEqual(prop.estado, Propuesta.Estado.ACEPTADA)
        self.assertTrue(Mensaje.objects.filter(tipo="sistema", propuesta=prop).exists())
        tratos = self.client.get(reverse("chat:tratos")).content.decode()
        self.assertIn("300 polos jersey", tratos)
        self.assertIn("Trato cerrado", tratos)

    def test_nueva_propuesta_reemplaza_la_pendiente(self):
        self._proponer()
        self._proponer(precio_unitario="8.00")
        estados = list(Propuesta.objects.order_by("id").values_list("estado", flat=True))
        self.assertEqual(estados, ["retirada", "pendiente"])

    def test_propuesta_con_errores_junto_al_campo(self):
        r = self._proponer(precio_unitario="", adelanto="9999", fecha_entrega="2020-01-01")
        self.assertEqual(r.status_code, 400)
        html = r.content.decode()
        self.assertIn("Pon el precio por unidad o el total.", html)
        self.assertIn("La fecha de entrega ya pasó.", html)
        self.assertIn('aria-invalid="true"', html)
        self.assertEqual(Propuesta.objects.count(), 0)

    def test_sondeo_reemplaza_la_tarjeta_al_responder(self):
        self._proponer()
        prop = Propuesta.objects.get()
        ultimo = Mensaje.objects.order_by("-id").first().id
        self.client.force_login(self.marca)
        self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "cambio"})
        self.client.force_login(self.taller)
        d = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + f"?desde={ultimo}", **FETCH).json()
        self.assertEqual(len(d["mensajes"]), 1)
        self.assertIn("pidió cambios", d["mensajes"][0]["html"])
        self.assertIn("Pidió cambios", d["mensajes"][0]["reemplazar"]["html"])

    def test_whatsapp_solo_si_los_dos_aceptan_y_sin_numero_en_html(self):
        url = reverse("chat:abrir_whatsapp", args=[self.conv.pk])
        self.client.force_login(self.taller)
        self.client.post(reverse("chat:compartir_whatsapp", args=[self.conv.pk]))
        r = self.client.get(url)
        self.assertNotIn("wa.me", r.get("Location", ""))
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertNotIn("955000171", html)
        self.client.force_login(self.marca)
        self.client.post(reverse("chat:compartir_whatsapp", args=[self.conv.pk]))
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertNotIn("955000172", html)
        self.assertIn(url, html)
        r = self.client.get(url)
        self.assertTrue(r["Location"].startswith("https://wa.me/51955000172"))

    def test_resena_con_trato(self):
        self._proponer()
        self.client.force_login(self.marca)
        self.client.post(reverse("chat:responder", args=[Propuesta.objects.get().pk]), {"accion": "aceptar"})
        from resenas import servicios as resenas_srv
        r, _ = resenas_srv.guardar(self.ficha, self.marca, "Me confeccionó", [5, 5, 5, 5], "Muy bien, cumplió.")
        self.assertTrue(r.con_trato)
        otro = Usuario.objects.create_user("955000173", "Otro", celular_verificado=True)
        r2, _ = resenas_srv.guardar(self.ficha, otro, "Me confeccionó", [4, 4, 4, 4], "Bien.")
        self.assertFalse(Resena.objects.get(pk=r2.pk).con_trato)

    def test_intruso_no_responde_ni_abre_whatsapp(self):
        self._proponer()
        intruso = Usuario.objects.create_user("955000174", "Intruso", celular_verificado=True)
        self.client.force_login(intruso)
        r = self.client.post(reverse("chat:responder", args=[Propuesta.objects.get().pk]), {"accion": "aceptar"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.client.get(reverse("chat:abrir_whatsapp", args=[self.conv.pk])).status_code, 404)


class CouncilChatTests(ChatTratosTests):
    """Arreglos del council 25-11-2026 (UX, UI, a11y/QA)."""

    def test_nombre_nunca_es_tu(self):
        sin_nombre = Usuario.objects.create_user("955000175", "Usuario 0175", rol="taller", celular_verificado=True)
        self.assertNotEqual(servicios.nombre_de(sin_nombre), "Tú")
        self.assertEqual(servicios.nombre_de(sin_nombre), "Taller")
        Perfil.objects.create(tipo="taller", nombre="Costuras Rápidas", dueno=sin_nombre, da_servicio=True)
        self.assertEqual(servicios.nombre_de(sin_nombre), "Costuras Rápidas")

    def test_pido_cambios_lleva_motivo_y_precarga_la_contrapropuesta(self):
        self._proponer()
        prop = Propuesta.objects.get()
        self.client.force_login(self.marca)
        self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "cambio", "motivo": "S/ 7.50 por polo"})
        self.assertTrue(Mensaje.objects.filter(tipo="sistema", texto__contains="S/ 7.50 por polo").exists())
        self.client.force_login(self.taller)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + "?proponer=1").content.decode()
        self.assertIn("Enviar nueva propuesta", html)
        self.assertIn('value="300 polos jersey"', html)  # precargada
        self.assertIn('id="panel-propuesta" open', html)

    def test_contrapropuesta_no_precarga_el_total_viejo(self):
        """Claude 29-11-2026: al cambiar solo el precio, el total viejo (S/ 8 × 500) quedaba en el trato aceptado."""
        self._proponer()
        self.client.force_login(self.taller)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + "?proponer=1").content.decode()
        self.assertNotIn('value="2550', html)
        self._proponer(precio_unitario="7.50")
        self.assertEqual(str(Propuesta.objects.order_by("-id").first().total), "2250.00")

    def test_total_que_no_cuadra_con_cantidad_por_precio_da_error(self):
        r = self._proponer(precio_unitario="7.50", total="2550")
        self.assertEqual(r.status_code, 400)
        self.assertIn("300 × S/ 7.50 = S/ 2,250.00, pero pusiste S/ 2,550.00", r.content.decode())
        self.assertEqual(Propuesta.objects.count(), 0)
        self.assertEqual(self._proponer(precio_unitario="7.50", total="2250").status_code, 302)

    def test_reemplazo_avisa_y_actualiza_la_tarjeta_vieja(self):
        self._proponer()
        ultimo = Mensaje.objects.order_by("-id").first().id
        self._proponer(precio_unitario="8.00")
        self.client.force_login(self.marca)
        d = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + f"?desde={ultimo}", **FETCH).json()
        reemplazos = [m["reemplazar"]["html"] for m in d["mensajes"] if "reemplazar" in m]
        self.assertTrue(reemplazos and "Reemplazada" in reemplazos[0] and 'value="aceptar"' not in reemplazos[0])

    def test_sondeo_solo_marca_leido_con_pestana_visible(self):
        Mensaje.objects.create(conversacion=self.conv, autor=self.taller, texto="Hola")
        self.client.force_login(self.marca)
        self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + "?desde=0", **FETCH)
        self.assertEqual(sin_leer_total(self.marca), 1)
        self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + "?desde=0&visible=1", **FETCH)
        self.assertEqual(sin_leer_total(self.marca), 0)

    def test_sondeo_actualiza_panel_whatsapp(self):
        ultimo = 0
        self.client.force_login(self.taller)
        self.client.post(reverse("chat:compartir_whatsapp", args=[self.conv.pk]))
        self.client.force_login(self.marca)
        d = self.client.get(reverse("chat:detalle", args=[self.conv.pk]) + f"?desde={ultimo}", **FETCH).json()
        self.assertIn("ya aceptó", d["wa_html"])
