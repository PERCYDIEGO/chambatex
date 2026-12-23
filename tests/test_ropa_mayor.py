from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import DIAS_OTROS_LEADS, Aviso
from avisos.views import AvisoForm
from directorio.contacto import texto_aviso
from directorio.models import Rubro, TipoMaquina, Zona


class RopaMayorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.maquina = TipoMaquina.objects.get(slug="remalladora")
        cls.rubro = Rubro.objects.create(nombre="Avíos de prueba", slug="avios-de-prueba")
        cls.zona = Zona.objects.filter(activo=True).first()

    def setUp(self):
        cache.clear()

    def aviso(self, tipo, titulo, categoria="ropa", dias=0, con_ref=True):
        ahora = timezone.now()
        return Aviso.objects.create(
            tipo=tipo, categoria=categoria, titulo=titulo, detalle="Disponible por el momento.",
            origen=Aviso.Origen.IMPORTADO, origen_ref=f"buzon:{titulo}" if con_ref else "",
            enlace="https://example.test/publicacion", creado=ahora - timedelta(days=dias),
            vence=ahora + timedelta(days=1), zona=self.zona,
        )

    def test_sin_avisos_de_ropa_no_lista_otra_cosa(self):
        """22-12-2026: con cero avisos de ropa el filtro se ignoraba y salían máquinas bajo «Ropa por mayor en venta»."""
        for tipo in ("venta", "compra"):
            self.aviso(tipo, "Remalladora de prueba", categoria="maquina")
            r = self.client.get("/avisos/", {"tipo": tipo, "categoria": "ropa"})
            self.assertEqual(r.context["pagina"].paginator.count, 0)
            self.assertTrue(r.context["filtros_chips"])

    def test_categoria_en_venta_y_compra(self):
        venta = self.aviso("venta", "Polos para revender")
        compra = self.aviso("compra", "Camisas para tienda")
        for aviso, otro, titulo in (
            (venta, compra, "Ropa por mayor en venta"),
            (compra, venta, "Buscan comprar ropa por mayor"),
        ):
            with self.subTest(tipo=aviso.tipo):
                self.aviso(aviso.tipo, "Remalladora de prueba", categoria="maquina")
                self.aviso(aviso.tipo, "Hilos de prueba", categoria="insumo")
                respuesta = self.client.get("/avisos/", {"tipo": aviso.tipo, "categoria": "ropa"})
                self.assertEqual(list(respuesta.context["pagina"]), [aviso])
                self.assertContains(respuesta, f"<h1>{titulo}</h1>")
                self.assertContains(respuesta, f'?tipo={aviso.tipo}&amp;categoria=ropa"')
                for categoria in ("maquina", "insumo"):
                    respuesta = self.client.get("/avisos/", {"tipo": aviso.tipo, "categoria": categoria})
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertNotContains(respuesta, f'id="aviso-{aviso.pk}"')
                    self.assertNotContains(respuesta, f'id="aviso-{otro.pk}"')
        for ruta in ("/maquinas/", "/tiendas/"):
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta, follow=True)
                self.assertNotContains(respuesta, venta.titulo)
                self.assertNotContains(respuesta, compra.titulo)

    def test_filtros_laterales_ignoran_campos_ajenos_a_ropa(self):
        for tipo in ("venta", "compra"):
            with self.subTest(tipo=tipo):
                aviso = self.aviso(tipo, f"Lote de pantalones para {tipo}")
                otro = self.aviso(tipo, f"Máquina para {tipo}", categoria="maquina")
                Aviso.objects.filter(pk=otro.pk).update(tipo_maquina=self.maquina, marca="Marca de prueba",
                                                        estado_item="usada", rubro=self.rubro)
                parametros = {"tipo": tipo, "categoria": "ropa", "tipo_maquina": self.maquina.slug,
                              "marca": "Marca de prueba", "estado_item": "usada", "rubro": self.rubro.slug}
                respuesta = self.client.get("/avisos/", parametros)
                self.assertEqual(list(respuesta.context["pagina"]), [aviso])
                for clave in ("tipo_maquina", "marca", "estado_item", "rubro"):
                    self.assertNotContains(respuesta, f'name="{clave}"')

    def test_formulario_acepta_ropa_y_limpia_campos_de_otras_categorias(self):
        for tipo in ("venta", "compra"):
            with self.subTest(tipo=tipo):
                form = AvisoForm({"tipo": tipo, "categoria": "ropa", "titulo": "Ropa en lotes",
                                 "detalle": "Prendas por docena", "zona": self.zona.pk,
                                 "tipo_maquina": self.maquina.pk, "marca": "Marca de prueba",
                                 "estado_item": "usada", "rubro": self.rubro.pk}, rol="particular")
                self.assertTrue(form.is_valid(), form.errors)
                aviso = form.save()
                self.assertEqual(aviso.categoria, Aviso.Categoria.ROPA)
                self.assertEqual((aviso.tipo_maquina_id, aviso.marca, aviso.estado_item, aviso.rubro_id),
                                 (None, "", "", None))
                aviso.estado_item = "usada"
                aviso.rubro = self.rubro
                self.assertEqual(aviso.que_es, "Ropa por mayor")

    def test_importado_sin_ficha_en_lista_y_detalle(self):
        for tipo, etiqueta in (("venta", "Vendedor"), ("compra", "Comprador")):
            with self.subTest(tipo=tipo):
                aviso = self.aviso(tipo, "Prendas por docena")
                lista = f"/avisos/?tipo={tipo}&categoria=ropa"
                for ruta in (lista, f"/avisos/{aviso.pk}/"):
                    respuesta = self.client.get(ruta)
                    self.assertContains(respuesta, f'href="{aviso.enlace}"')
                    self.assertContains(respuesta, "Ver publicación")
                    self.assertContains(respuesta, f"<b>{etiqueta}</b>")
                    self.assertContains(respuesta, "Contacto por su publicación")
                self.assertEqual(respuesta.context["volver"], lista)
                self.assertContains(respuesta, "Volver a Ropa por mayor")
                if tipo == "venta":
                    self.assertContains(respuesta, "Publica tu ropa por mayor gratis, con foto y precio.")

    def test_importado_sin_ficha_y_sin_ref_del_buzon_queda_fuera_del_listado(self):
        aviso = self.aviso("venta", "Casacas que no deben salir", con_ref=False)
        respuesta = self.client.get("/avisos/?tipo=venta&categoria=ropa")
        self.assertNotContains(respuesta, aviso.titulo)
        self.assertContains(respuesta, "Todavía no hay avisos de ropa por mayor en venta.")
        respuesta = self.client.get("/avisos/?tipo=compra&categoria=ropa")
        self.assertContains(respuesta, "Todavía no hay avisos de personas que buscan comprar ropa por mayor.")

    def test_vigencia_de_ropa_y_compra_de_maquina(self):
        venta = self.aviso("venta", "Pantalones por docena", dias=10)
        compra = self.aviso("compra", "Chompas por lote", dias=10)
        self.aviso("venta", "Lote que ya no sale", dias=DIAS_OTROS_LEADS + 1)
        maquina = self.aviso("compra", "Busco una remalladora", categoria="maquina", dias=20)
        self.assertCountEqual(Aviso.vigentes(), [venta, compra, maquina])

    def test_mensajes_sugeridos_para_ropa(self):
        venta = Aviso(tipo="venta", categoria="ropa", titulo="Polos por docena")
        compra = Aviso(tipo="compra", categoria="ropa", titulo="Polos por docena")
        self.assertIn("vi que vendes «Polos por docena». ¿Cuál es el precio por mayor y desde cuántas prendas?",
                      texto_aviso(venta))
        self.assertIn("vi que buscas «Polos por docena». Vendo ropa por mayor. ¿Te paso fotos y precios?",
                      texto_aviso(compra))
