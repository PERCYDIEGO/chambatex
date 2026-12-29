"""Percy 29-12-2026: eliminar un chat como en WhatsApp, solo para quien lo elimina."""
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.fields.files import FieldFile
from django.test import TestCase
from django.urls import reverse

from chat import servicios
from chat.models import Mensaje, Participante, Propuesta
from cuentas.models import Usuario


class EliminarChatTests(TestCase):
    def setUp(self):
        self.yo, self.otro, self.ajeno = [
            Usuario.objects.create_user(f"90000050{i}", n, celular_verificado=True)
            for i, n in enumerate(("Ana Prueba", "Beto Prueba", "Carla Prueba"))]
        self.conv, _, _ = servicios.obtener_o_crear_directa(self.yo, self.otro)
        self.escribe(self.otro, "gamuza antigua")
        self.escribe(self.yo, "respuesta antigua")
        self.url = reverse("chat:detalle", args=[self.conv.pk])
        self.client.force_login(self.yo)

    def escribe(self, autor, texto):
        return Mensaje.objects.create(conversacion=self.conv, autor=autor, texto=texto)

    def eliminar(self):
        self.client.get(self.url)
        return self.client.post(reverse("chat:eliminar", args=[self.conv.pk]), follow=True)

    def lista(self, **datos):
        return self.client.get(reverse("chat:bandeja"), datos).context["conversaciones"]

    def test_se_borra_solo_para_mi(self):
        self.assertContains(self.client.get(self.url), "Eliminar chat")
        self.assertContains(self.eliminar(), "Chat eliminado")
        self.assertEqual(self.lista(), [])
        self.assertNotContains(self.client.get(self.url), "antigua")
        self.assertEqual(self.client.get(self.url, {"desde": "0"}).json()["mensajes"], [])
        self.client.force_login(self.otro)
        self.assertEqual(self.lista(), [self.conv])
        self.assertContains(self.client.get(self.url), "gamuza antigua")

    def test_vuelve_con_un_mensaje_nuevo_y_sin_lo_anterior(self):
        self.eliminar()
        self.escribe(self.otro, "hola de nuevo")
        [fila] = self.lista()
        self.assertEqual((fila.ultimo.texto, fila.sin_leer), ("hola de nuevo", 1))
        self.assertEqual(servicios.sin_leer_total(self.yo), 1)
        self.assertEqual(self.lista(q="gamuza"), [])
        self.assertEqual(self.lista(q="nuevo"), [self.conv])
        self.assertNotContains(self.client.get(self.url), "antigua")

    def test_no_pierde_lo_que_llego_sin_verse(self):
        self.client.get(self.url)
        self.escribe(self.otro, "llegó mientras confirmaba")
        self.client.post(reverse("chat:eliminar", args=[self.conv.pk]))
        self.assertEqual([c.ultimo.texto for c in self.lista()], ["llegó mientras confirmaba"])

    def test_no_pierde_lo_que_el_sondeo_pinto_detras_del_dialogo(self):
        visto = self.conv.mensajes.last().pk
        self.escribe(self.otro, "llegó detrás")
        self.client.get(self.url, {"desde": visto})
        self.client.post(reverse("chat:eliminar", args=[self.conv.pk]), {"visto": visto})
        self.assertEqual([c.ultimo.texto for c in self.lista()], ["llegó detrás"])
        self.assertEqual(self.lista()[0].sin_leer, 1)

    def test_foto_que_termina_de_subir_despues_no_se_pierde(self):
        foto = SimpleUploadedFile("a.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")
        subir = FieldFile.save

        def lento(*a, **k):
            self.escribe(self.yo, "ok")
            servicios.eliminar_para(self.conv, self.yo)
            return subir(*a, **k)
        self.client.force_login(self.otro)
        with patch.object(FieldFile, "save", lento):
            r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"adjunto": foto}, headers={"X-Requested-With": "fetch"})
        self.assertEqual(r.status_code, 200, r.content)
        self.client.force_login(self.yo)
        self.assertEqual(self.lista(), [self.conv])
        archivo = reverse("chat:adjunto", args=[r.json()["id"]])
        r = self.client.get(archivo)
        self.assertEqual(r.status_code, 200)
        r.close()
        self.eliminar()
        self.assertEqual(self.client.get(archivo).status_code, 404)

    def test_mensaje_oculto_no_lo_devuelve(self):
        self.eliminar()
        Mensaje.objects.filter(pk=self.escribe(self.otro, "moderado").pk).update(oculto=True)
        self.assertEqual(self.lista(), [])

    def test_propuesta_eliminada_no_queda_por_responder_y_el_trato_se_conserva(self):
        servicios.proponer(self.conv, self.otro, que="Polos")
        Propuesta.objects.create(conversacion=self.conv, autor=self.otro, que="Buzos", estado=Propuesta.Estado.ACEPTADA)
        self.eliminar()
        self.assertEqual(self.client.get(self.url).context["verif_pend"], [])
        self.escribe(self.otro, "hola")
        self.assertEqual(self.lista(ver="responder"), [])
        self.assertContains(self.client.get(reverse("chat:tratos")), "Buzos")

    def test_no_se_cita_lo_eliminado(self):
        viejo = self.conv.mensajes.first()
        self.eliminar()
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "x", "responde_a": viejo.pk})
        self.assertFalse(Mensaje.objects.filter(texto="x").exists())
        self.assertEqual(r.status_code, 302)

    def test_chat_vacio_tambien_se_elimina(self):
        self.conv.mensajes.all().delete()
        self.eliminar()
        self.assertEqual(self.lista(), [])

    def test_ajeno_y_get_no_eliminan(self):
        ruta = reverse("chat:eliminar", args=[self.conv.pk])
        self.assertEqual(self.client.get(ruta).status_code, 405)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.post(ruta).status_code, 404)
        self.assertFalse(Participante.objects.exclude(eliminado_hasta=None).exists())
