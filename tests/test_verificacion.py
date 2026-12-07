"""Verificación de talleres, maquinistas y proveedores (Percy 03-12-2026): no es obligatoria al registrarse, sí antes
de cerrar un trato en el chat. Los documentos son privados y en la ficha solo sale el sello."""
import io
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from avisos import servicios as avisos_srv
from avisos.models import Aviso
from chat.models import Mensaje, Propuesta
from chat.servicios import obtener_o_crear_directa
from cuentas.models import Usuario
from directorio import verificacion as verif
from directorio.models import DocumentoVerificacion, Perfil, Verificacion

MEDIA = tempfile.mkdtemp()


def foto(nombre="f.jpg"):
    b = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(b, "JPEG")
    return SimpleUploadedFile(nombre, b.getvalue(), content_type="image/jpeg")


def pdf(nombre="recibo.pdf", contenido=b"%PDF-1.4\n%%EOF"):
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


@override_settings(MEDIA_ROOT=MEDIA)
class VerificacionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.cliente = Usuario.objects.create_user("955000271", "Marca Sol", rol="cliente", celular_verificado=True)
        self.taller = Usuario.objects.create_user("955000272", "Taller Luz", rol="taller", celular_verificado=True)
        self.ficha = Perfil.objects.create(tipo="taller", nombre="Confecciones Luz", dueno=self.taller, da_servicio=True)
        self.aviso = avisos_srv.publicar(self.cliente, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 300 polos", detalle="Jersey.")
        self.conv, _, _ = obtener_o_crear_directa(self.taller, self.cliente, aviso=self.aviso)

    def _proponer(self):
        self.client.force_login(self.taller)
        self.client.post(reverse("chat:proponer", args=[self.conv.pk]),
                         {"que": "300 polos", "cantidad": "300", "precio_unitario": "8.50", "fecha_entrega": "", "adelanto": "", "nota": ""})
        return Propuesta.objects.get(estado="pendiente")

    def _subir_todo(self, enviar=True):
        self.client.force_login(self.taller)
        datos = {"doc_recibo": [pdf()], "doc_local": [foto("contrato.jpg")], "tipo_local": "alquiler",
                 "doc_maquinas": [foto(f"m{i}.jpg") for i in range(1, 5)], "doc_personal": [foto("p.jpg")],
                 "video_url": "https://www.youtube.com/watch?v=taller",
                 "num_maquinas": "12", "num_personas": "8", "permiso_fotos": "1"}
        if enviar:
            datos["enviar"] = "1"
        return self.client.post(reverse("directorio:verificar"), datos)

    # --- no es obligatoria al inicio ---
    def test_registrarse_y_conversar_no_pide_verificacion(self):
        self.client.force_login(self.taller)
        r = self.client.post(reverse("chat:enviar", args=[self.conv.pk]), {"texto": "Hola, ¿qué tela es?"})
        self.assertIn(r.status_code, (200, 302))
        self.assertTrue(Mensaje.objects.filter(conversacion=self.conv, texto__startswith="Hola").exists())

    # --- sí antes del trato ---
    def test_no_se_cierra_el_trato_sin_verificacion_y_avisa_en_el_chat(self):
        prop = self._proponer()
        self.assertTrue(Mensaje.objects.filter(conversacion=self.conv, tipo="sistema", texto__startswith="Para cerrar el trato").exists())
        self.client.force_login(self.cliente)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("todavía no está verificado", html)
        r = self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "aceptar"}, follow=True)
        prop.refresh_from_db()
        self.assertEqual(prop.estado, Propuesta.Estado.PENDIENTE)
        self.assertContains(r, "debe estar verificado")
        # el taller ve el botón para verificarse con regreso al chat
        self.client.force_login(self.taller)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("Verificar ahora", html)
        self.assertIn(reverse("directorio:verificar") + "?volver=", html)

    def test_el_aviso_del_chat_sale_una_sola_vez(self):
        self._proponer()
        self._proponer()
        self.assertEqual(Mensaje.objects.filter(conversacion=self.conv, texto__startswith="Para cerrar el trato").count(), 1)

    def test_flujo_completo_subir_enviar_aprobar_y_cerrar(self):
        prop = self._proponer()
        with mock.patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            r = self._subir_todo()
        self.assertEqual(r.status_code, 302)
        v = Verificacion.objects.get(perfil=self.ficha)
        self.assertEqual(v.estado, Verificacion.Estado.REVISION)
        self.assertEqual(v.documentos.count(), 7)
        self.assertEqual(v.video_url, "https://www.youtube.com/watch?v=taller")
        self.assertEqual(v.documentos.filter(tipo="alquiler").count(), 1)
        self.assertTrue(tg.called and "Verificación por revisar" in tg.call_args[0][0])
        # en revisión: todavía no cierra, pero el cliente ve que ya la envió
        self.client.force_login(self.cliente)
        html = self.client.get(reverse("chat:detalle", args=[self.conv.pk])).content.decode()
        self.assertIn("ya envió su verificación", html)
        # aprobada: avisa en el chat y se cierra el trato
        verif.aprobar(v)
        self.assertTrue(Mensaje.objects.filter(conversacion=self.conv, texto__contains="ya está verificado").exists())
        self.client.post(reverse("chat:responder", args=[prop.pk]), {"accion": "aceptar"})
        prop.refresh_from_db()
        self.assertEqual(prop.estado, Propuesta.Estado.ACEPTADA)

    def test_incompleta_no_se_envia_y_dice_que_falta(self):
        self.client.force_login(self.taller)
        r = self.client.post(reverse("directorio:verificar"), {"doc_recibo": [pdf()], "enviar": "1"}, follow=True)
        v = Verificacion.objects.get(perfil=self.ficha)
        self.assertEqual(v.estado, Verificacion.Estado.BORRADOR)
        self.assertContains(r, "Para enviarla falta")
        self.assertContains(r, "Fotos de tus máquinas")

    def test_pide_permiso_de_las_personas_de_las_fotos(self):
        self.client.force_login(self.taller)
        datos = {"doc_recibo": [pdf()], "doc_local": [foto()], "doc_maquinas": [foto(f"m{i}.jpg") for i in range(4)],
                 "doc_personal": [foto()], "video_url": "https://youtu.be/taller",
                 "num_maquinas": "4", "num_personas": "2", "enviar": "1"}
        r = self.client.post(reverse("directorio:verificar"), datos, follow=True)
        self.assertEqual(Verificacion.objects.get().estado, "borrador")
        self.assertContains(r, "permiso de las personas")

    def test_pide_minimo_4_fotos_de_maquinas(self):
        self.client.force_login(self.taller)
        datos = {"doc_recibo": [pdf()], "doc_local": [foto()], "doc_maquinas": [foto(f"m{i}.jpg") for i in range(3)],
                 "doc_personal": [foto()], "video_url": "https://youtu.be/taller",
                 "num_maquinas": "3", "num_personas": "2", "permiso_fotos": "1", "enviar": "1"}
        r = self.client.post(reverse("directorio:verificar"), datos, follow=True)
        self.assertEqual(Verificacion.objects.get().estado, "borrador")
        self.assertContains(r, "Fotos de tus máquinas")

    def test_pide_video_para_la_capacidad(self):
        self.client.force_login(self.taller)
        datos = {"doc_recibo": [pdf()], "doc_local": [foto()],
                 "doc_maquinas": [foto(f"m{i}.jpg") for i in range(4)], "doc_personal": [foto()],
                 "num_maquinas": "4", "num_personas": "2", "permiso_fotos": "1", "enviar": "1"}
        r = self.client.post(reverse("directorio:verificar"), datos, follow=True)
        self.assertEqual(Verificacion.objects.get().estado, "borrador")
        self.assertContains(r, "Video corto del taller")

    def test_video_tiene_que_ser_enlace(self):
        self.client.force_login(self.taller)
        datos = {"doc_recibo": [pdf()], "doc_local": [foto()],
                 "doc_maquinas": [foto(f"m{i}.jpg") for i in range(4)], "doc_personal": [foto()],
                 "video_url": "no-es-un-enlace", "num_maquinas": "4", "num_personas": "2",
                 "permiso_fotos": "1", "enviar": "1"}
        r = self.client.post(reverse("directorio:verificar"), datos, follow=True)
        self.assertEqual(Verificacion.objects.get().estado, "borrador")
        self.assertContains(r, "enlace completo del video")

    def test_archivos_malos_se_rechazan(self):
        self.client.force_login(self.taller)
        falso = SimpleUploadedFile("recibo.pdf", b"<html>no</html>", content_type="application/pdf")
        r = self.client.post(reverse("directorio:verificar"), {"doc_recibo": [falso], "doc_maquinas": [pdf("m.pdf")]}, follow=True)
        self.assertContains(r, "no es un PDF válido")
        self.assertContains(r, "Aquí van fotos")
        self.assertFalse(DocumentoVerificacion.objects.exists())

    def test_las_fotos_se_guardan_sin_exif_y_en_privado(self):
        self.client.force_login(self.taller)
        self.client.post(reverse("directorio:verificar"), {"doc_maquinas": [foto()]})
        d = DocumentoVerificacion.objects.get()
        self.assertTrue(d.archivo.name.endswith(".webp"))
        self.assertTrue(d.archivo.name.startswith("verificacion/"))
        self.assertIs(type(d.archivo.storage), type(DocumentoVerificacion._meta.get_field("archivo").storage))

    def test_otro_usuario_no_quita_documentos(self):
        self.client.force_login(self.taller)
        self.client.post(reverse("directorio:verificar"), {"doc_maquinas": [foto()]})
        d = DocumentoVerificacion.objects.get()
        self.client.force_login(self.cliente)
        r = self.client.post(reverse("directorio:verificar_quitar", args=[d.pk]))
        self.assertEqual(r.status_code, 404)
        self.client.force_login(self.taller)
        self.client.post(reverse("directorio:verificar_quitar", args=[d.pk]))
        self.assertFalse(DocumentoVerificacion.objects.exists())

    def test_enviada_no_se_puede_cambiar(self):
        with mock.patch("sitio.notificaciones.avisar_telegram"):
            self._subir_todo()
        d = DocumentoVerificacion.objects.first()
        self.client.post(reverse("directorio:verificar_quitar", args=[d.pk]))
        self.assertTrue(DocumentoVerificacion.objects.filter(pk=d.pk).exists())

    def test_rechazo_avisa_y_se_puede_corregir(self):
        self._proponer()
        with mock.patch("sitio.notificaciones.avisar_telegram"):
            self._subir_todo()
        v = Verificacion.objects.get()
        verif.rechazar(v, "El recibo no se lee.")
        self.assertTrue(Mensaje.objects.filter(conversacion=self.conv, texto__contains="necesita una corrección").exists())
        self.client.force_login(self.taller)
        html = self.client.get(reverse("directorio:verificar")).content.decode()
        self.assertIn("El recibo no se lee.", html)
        self.assertIn("Enviar a revisión", html)

    def test_volver_solo_acepta_rutas_internas(self):
        self.client.force_login(self.taller)
        html = self.client.get(reverse("directorio:verificar") + "?volver=https://malo.com/").content.decode()
        self.assertNotIn('href="https://malo.com', html)
        self.assertNotIn('value="https://malo.com', html)

    # --- sello público ---
    def test_sello_en_la_ficha_y_filtro_sin_documentos_en_el_html(self):
        with mock.patch("sitio.notificaciones.avisar_telegram"):
            self._subir_todo()
        v = Verificacion.objects.get()
        html = self.client.get(self.ficha.get_absolute_url()).content.decode()
        self.assertNotIn("Verificado por", html)
        verif.aprobar(v)
        html = self.client.get(self.ficha.get_absolute_url()).content.decode()
        self.assertIn("Verificado por", html)
        self.assertIn("Capacidad comprobada", html)
        self.assertIn("Personal trabajando", html)
        self.assertIn("12 máquinas", html)
        self.assertNotIn("verificacion/", html)  # los documentos nunca salen en la web
        r = self.client.get("/talleres/?verif=doc")
        self.assertContains(r, "Confecciones Luz")

    def test_los_sellos_siguen_cuando_se_borran_los_documentos(self):
        with mock.patch("sitio.notificaciones.avisar_telegram"):
            self._subir_todo()
        v = Verificacion.objects.get()
        verif.aprobar(v)
        v.documentos.exclude(tipo="maquinas").delete()
        v.refresh_from_db()
        self.assertTrue(v.sello_direccion and v.sello_capacidad and v.sello_personal)
        html = self.client.get(self.ficha.get_absolute_url()).content.decode()
        self.assertIn("Capacidad comprobada", html)
        self.assertIn("Personal trabajando", html)

    def test_maquinista_tiene_sellos_de_identidad_y_trabajo(self):
        maq = Usuario.objects.create_user("955000274", "Rosa", rol="maquinista", celular_verificado=True)
        perfil = Perfil.objects.create(tipo="maquinista", nombre="Rosa", dueno=maq)
        v = Verificacion.objects.create(perfil=perfil)
        for tipo in (DocumentoVerificacion.Tipo.DNI, DocumentoVerificacion.Tipo.RECIBO,
                     DocumentoVerificacion.Tipo.TRABAJO):
            DocumentoVerificacion.objects.create(verificacion=v, tipo=tipo, archivo=foto(f"{tipo}.jpg"))
        verif.aprobar(v)
        html = self.client.get(perfil.get_absolute_url()).content.decode()
        self.assertIn("DNI y domicilio revisados", html)
        self.assertIn("Trabajo comprobado", html)

    def test_el_sello_vence(self):
        v = Verificacion.objects.create(perfil=self.ficha)
        verif.aprobar(v)
        self.assertTrue(self.ficha.verificado_docs)
        Verificacion.objects.filter(pk=v.pk).update(vence=timezone.now() - timedelta(days=1))
        self.ficha.refresh_from_db()
        self.assertFalse(Perfil.objects.get(pk=self.ficha.pk).verificado_docs)

    # --- quiénes deben verificarse ---
    def test_cliente_no_necesita_verificarse_pero_maquinista_si(self):
        verif.aprobar(Verificacion.objects.create(perfil=self.ficha))
        self.assertEqual(verif.pendientes_para_trato(self.conv), [])
        maq = Usuario.objects.create_user("955000273", "Rosa", rol="maquinista", celular_verificado=True)
        Perfil.objects.create(tipo="maquinista", nombre="Rosa", dueno=maq)
        conv2, _, _ = obtener_o_crear_directa(self.taller, maq)
        pend = verif.pendientes_para_trato(conv2)
        self.assertEqual([p["usuario"] for p in pend], [maq])
        html = self.client.get(reverse("directorio:verificar")).status_code
        self.client.force_login(maq)
        html = self.client.get(reverse("directorio:verificar")).content.decode()
        self.assertIn("Tu DNI", html)
        self.assertNotIn("Personas que trabajan", html)

    def test_cliente_sin_ficha_se_verifica_con_su_cuenta(self):
        # Percy 07-12-2026: «que todos puedan verificarse… cliente etc.» (antes se lo mandaba a Mi ficha)
        self.client.force_login(self.cliente)
        r = self.client.get(reverse("directorio:verificar"))
        self.assertContains(r, "Verifica tu cuenta")

    def test_tienda_sin_ficha_verificable_va_a_mi_ficha(self):
        tienda = Usuario.objects.create_user("955000279", "Tienda Sol", rol="tienda")
        self.client.force_login(tienda)
        r = self.client.get(reverse("directorio:verificar"))
        self.assertRedirects(r, reverse("directorio:mi_ficha"), fetch_redirect_response=False)

    # --- privacidad: se borran 30 días después de revisar ---
    def test_borra_documentos_revisados_y_deja_fotos_de_maquinas(self):
        with mock.patch("sitio.notificaciones.avisar_telegram"):
            self._subir_todo()
        v = Verificacion.objects.get()
        verif.aprobar(v)
        self.assertEqual(verif.borrar_documentos_revisados(), 0)
        Verificacion.objects.filter(pk=v.pk).update(revisada=timezone.now() - timedelta(days=31))
        self.assertEqual(verif.borrar_documentos_revisados(), 3)
        self.assertEqual(set(v.documentos.values_list("tipo", flat=True)), {"maquinas"})
        v.refresh_from_db()
        self.assertTrue(v.docs_borrados and v.vigente)
