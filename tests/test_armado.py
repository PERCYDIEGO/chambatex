"""Pruebas del módulo Armado de Prendas - ChambaTex."""

from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse

from armado.models import (PrendaArmado, OperacionArmado, RecetaPrenda, RecetaOperacion, CostoOperacion,
                           ComentarioArmado, ReaccionArmado)
from directorio.models import Prenda


class ArmadoViewsTest(TestCase):

    def setUp(self):
        self.client = Client()

        # Prenda de catálogo ChambaTex
        prenda_cat = Prenda.objects.create(nombre="Polo básico", slug="polo-basico", orden=1)

        # Prenda de armado
        self.prenda_armado = PrendaArmado.objects.create(
            codigo="polo-basico",
            prenda_catalogo=prenda_cat,
            orden=1,
            descripcion="Polo básico en tejido de punto"
        )

        # Receta con precio de maquilaje S/ 2.50
        self.receta = RecetaPrenda.objects.create(
            prenda=self.prenda_armado,
            total_operaciones=5,
            costo_referencia_total=2.50
        )

    def test_armado_index_view(self):
        """La vista principal debe responder 200 y mostrar el precio de maquilaje."""
        url = reverse('armado:index')
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Armado de prendas')
        # Percy 09-12-2026: sin precio por operación no sale en la portada (antes iba en «Por categoría»)
        self.assertNotContains(response, 'Polo básico')
        self.assertContains(response, 'Todavía no hay prendas con precio de armado')

    def test_armado_detalle_view(self):
        """La vista de detalle debe responder 200 y mostrar costo_maquilaje."""
        url = reverse('armado:detalle', kwargs={'codigo': 'polo-basico'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Polo básico')
        self.assertContains(response, '2.50')  # Precio de maquilaje S/ 2.50

    def test_armado_calculadora_view(self):
        """La vista calculadora debe responder 200 y mostrar costo_maquilaje."""
        url = reverse('armado:calculadora', kwargs={'codigo': 'polo-basico'})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Polo básico')
        self.assertContains(response, '2.50')  # Precio de maquilaje S/ 2.50


class TarifarioArmadoTest(TestCase):
    """Tips de precio por operación (Percy 07-12-2026): 10 prendas, dibujo numerado, comentarios y reacciones con cuenta."""

    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command
        from io import StringIO
        for n in ["Polos", "Jeans", "Camisas", "Pantalones", "Poleras y hoodies", "Lencería"]:
            Prenda.objects.get_or_create(nombre=n, defaults={"slug": n.lower().replace(" ", "-")})
        call_command("cargar_tarifario", stdout=StringIO())

    def setUp(self):
        from django.contrib.auth import get_user_model
        self.U = get_user_model()

    def _usuario(self, cel="987654321"):
        return self.U.objects.create_user(cel, nombre="Rosa Taller", password="x-clave-123")

    def test_carga_10_prendas_y_polo_a_2_50(self):
        from decimal import Decimal
        recetas = RecetaPrenda.objects.filter(recetaoperacion__precio__isnull=False).distinct()
        self.assertGreaterEqual(recetas.count(), 10)
        polo = PrendaArmado.objects.get(codigo="polo-basico")
        self.assertEqual(polo.receta.costo_referencia_total, Decimal("2.50"))
        self.assertEqual(polo.receta.recetaoperacion_set.count(), 10)
        chino = PrendaArmado.objects.get(codigo="pantalon-chino")
        self.assertIsNone(chino.prenda_catalogo)          # prenda con nombre propio, sin catálogo
        self.assertEqual(chino.nombre_mostrar, "Pantalón chino")

    def test_cargar_dos_veces_no_duplica(self):
        from django.core.management import call_command
        from io import StringIO
        call_command("cargar_tarifario", stdout=StringIO())
        polo = PrendaArmado.objects.get(codigo="polo-basico")
        self.assertEqual(polo.receta.recetaoperacion_set.count(), 10)
        self.assertEqual(OperacionArmado.objects.filter(prenda=polo, codigo__startswith="t").count(), 10)

    def test_ficha_publica_numerada_sin_marca_hipertex(self):
        r = self.client.get(reverse("armado:detalle", args=["polo-basico"]))
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, "armado/tarifario.html")
        self.assertContains(r, "Pegar mangas")
        self.assertContains(r, "Remalladora")
        self.assertContains(r, "2.50")
        self.assertContains(r, 'id="tf-datos"')
        self.assertContains(r, "Entrar o crear cuenta")     # sin sesión: invita a entrar
        self.assertNotContains(r, "Hipertex")
        self.assertNotContains(r, "Pago al operario")        # solo precio de taller
        self.assertNotContains(r, "1.66")

    def test_indice_pone_primero_las_de_tarifario(self):
        r = self.client.get(reverse("armado:index"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Elige tu prenda")
        self.assertContains(r, "Pantalón chino")
        self.assertContains(r, "Tarifario real")                # el polo es real
        self.assertContains(r, "Estimado")                      # las demás se calculan y se dice
        self.assertContains(r, 'class="arm-mini"', count=10)  # mini dibujo de cada prenda con tarifario (09-12-2026)

    def test_indice_estima_el_pedido(self):
        """Percy 09-12-2026: sin calculadora en la portada (council UX/UI); «Publicar mi pedido» sigue con la prenda."""
        r = self.client.get(reverse("armado:index"), {"prenda": "polo-basico", "cantidad": "2,000"})
        self.assertNotContains(r, 'id="arm-total"')
        self.assertNotContains(r, 'class="arm-est"')
        self.assertContains(r, "?tipo=taller&amp;armado=polo-basico&amp;cantidad=2000")
        for malo in ("abc", "-5", "", "99999999"):             # entradas raras no rompen la página
            r = self.client.get(reverse("armado:index"), {"prenda": "no-existe", "cantidad": malo})
            self.assertEqual(r.status_code, 200)

    def test_consenso_talleres_y_precio_propio(self):
        """Percy 09-12-2026: votos de quien cose aparte, solo verificados; 3+ precios propios fijan el rango."""
        from armado.consenso import consenso
        from armado.models import ReaccionArmado
        from cuentas.models import Usuario
        polo = PrendaArmado.objects.get(codigo="polo-basico")
        polo.costo_total = 2.50
        for i, precio in enumerate(("3.00", "3.20", "3.40", "3.60", None)):
            u = Usuario.objects.create_user(celular=f"9100000{i:02d}", password="x", nombre="T", rol="taller",
                                            celular_verificado=True)
            ReaccionArmado.objects.create(prenda=polo, usuario=u, tipo="justo" if i else "bajo",
                                          precio_propio=Decimal(precio) if precio else None)
        sin = Usuario.objects.create_user(celular="910000099", password="x", nombre="F", rol="taller")
        ReaccionArmado.objects.create(prenda=polo, usuario=sin, tipo="alto")           # sin verificar: no cuenta
        cli = Usuario.objects.create_user(celular="910000098", password="x", nombre="C", rol="cliente",
                                          celular_verificado=True)
        ReaccionArmado.objects.create(prenda=polo, usuario=cli, tipo="alto")
        d = consenso([polo])[polo.id]
        self.assertEqual(d["cose"], {"justo": 4, "bajo": 1, "alto": 0, "total": 5})
        self.assertEqual(d["manda"]["alto"], 1)
        self.assertTrue(d["sello"])                                                    # 4/5 = 80 % justo
        self.assertEqual(d["rango_fuente"], "precio de 4 talleres")
        r = self.client.get(reverse("armado:index"))
        self.assertContains(r, "Validado por talleres")

    def test_mi_precio_solo_quien_cose(self):
        from armado.models import ReaccionArmado
        from cuentas.models import Usuario
        polo = PrendaArmado.objects.get(codigo="polo-basico")
        u = Usuario.objects.create_user(celular="910000050", password="x", nombre="T", rol="taller", celular_verificado=True)
        self.client.force_login(u)
        url = reverse("armado:mi_precio", args=["polo-basico"])
        self.client.post(url, {"precio": "3.5"})                                       # sin voto: no guarda
        self.assertFalse(ReaccionArmado.objects.filter(usuario=u).exists())
        ReaccionArmado.objects.create(prenda=polo, usuario=u, tipo="bajo")
        self.client.post(url, {"precio": "S/ 3,50"})
        self.assertEqual(ReaccionArmado.objects.get(usuario=u).precio_propio, Decimal("3.50"))
        self.client.post(url, {"precio": "9999"})                                      # absurdo: no cambia
        self.assertEqual(ReaccionArmado.objects.get(usuario=u).precio_propio, Decimal("3.50"))
        r = self.client.get(reverse("armado:detalle", args=["polo-basico"]))
        self.assertContains(r, "¿Cuánto cobras tú por prenda?")

    def test_indice_sin_prendas_sin_precio(self):
        """Percy 09-12-2026: la sección «Por categoría» (prendas sin precio) se quitó de la portada."""
        r = self.client.get(reverse("armado:index"))
        self.assertNotContains(r, "Por categoría")
        self.assertNotContains(r, "maquila ref.")

    def test_mini_dibujo_distingue_prendas(self):
        from armado.dibujo import mini_prenda
        polo = mini_prenda("superior", {"manga-corta", "cuello-redondo"})
        self.assertNotEqual(polo, mini_prenda("superior", {"manga-larga"}))
        self.assertIn('aria-hidden="true"', polo)
        self.assertIn('viewBox="10 -6', mini_prenda("superior", {"manga-larga", "capucha"}))
        self.assertEqual(mini_prenda("raro<script>", set()), mini_prenda("superior", set()))   # lista blanca
        camisa = mini_prenda("superior", {"cuello-camisero", "tapeta-pecho", "canesu"})
        pique = mini_prenda("superior", {"cuello-camisero", "tapeta-pecho"})
        self.assertEqual(camisa.count("m-btn"), 4); self.assertEqual(pique.count("m-btn"), 2)
        dib = {c: mini_prenda("pantalon", z) for c, z in {
            "jean": {"bolsillo-monedero", "bragueta", "canesu"}, "jogger": {"jareta", "puno"},
            "vestir": {"bolsillo-welt", "pinzas", "bragueta"}, "chino": {"bolsillo-welt", "pinzas", "bolsillo-monedero"}}.items()}
        self.assertEqual(len(set(dib.values())), 4)                       # los 4 pantalones se ven distintos
        self.assertNotEqual(mini_prenda("short", {"elastico"}), mini_prenda("short", {"bolsillo"}))  # bóxer ≠ bermuda

    def test_publicar_pedido_viene_llenado_desde_armado(self):
        u = self._usuario(); u.celular_verificado = True; u.rol = "cliente"; u.save()
        self.client.force_login(u)
        r = self.client.get(reverse("avisos:nuevo"), {"tipo": "taller", "armado": "pantalon-chino", "cantidad": "2500"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Busco taller para coser 2,500 pantalón chino")
        self.assertContains(r, "Cantidad: 2,500 prendas")

    def test_comentar_y_reaccionar_piden_cuenta(self):
        r = self.client.post(reverse("armado:comentar", args=["polo-basico"]), {"texto": "Cobro 2.80"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/", r["Location"])
        self.assertFalse(ComentarioArmado.objects.exists())
        self.client.post(reverse("armado:reaccionar", args=["polo-basico"]), {"tipo": "justo"})
        self.assertFalse(ReaccionArmado.objects.exists())

    def test_comentario_publicado_y_validado(self):
        self.client.force_login(self._usuario())
        url = reverse("armado:comentar", args=["polo-basico"])
        self.client.post(url, {"texto": "  "})
        self.assertFalse(ComentarioArmado.objects.exists())
        self.client.post(url, {"texto": "x" * 601})
        self.assertFalse(ComentarioArmado.objects.exists())
        r = self.client.post(url, {"texto": "En mi taller cobramos S/ 2.80 con hilos."})
        self.assertRedirects(r, reverse("armado:detalle", args=["polo-basico"]) + "#comentarios", fetch_redirect_response=False)
        r = self.client.get(reverse("armado:detalle", args=["polo-basico"]))
        self.assertContains(r, "cobramos S/ 2.80")
        self.assertContains(r, "Rosa Taller")

    def test_comentario_oculto_no_se_ve(self):
        c = ComentarioArmado.objects.create(prenda=PrendaArmado.objects.get(codigo="polo-basico"), autor=self._usuario(),
                                            texto="spam oculto", estado="oculto")
        r = self.client.get(reverse("armado:detalle", args=["polo-basico"]))
        self.assertNotContains(r, c.texto)

    def test_reaccion_una_por_usuario_y_se_quita(self):
        self.client.force_login(self._usuario())
        url = reverse("armado:reaccionar", args=["polo-basico"])
        self.client.post(url, {"tipo": "justo"})
        self.client.post(url, {"tipo": "alto"})
        self.assertEqual(ReaccionArmado.objects.count(), 1)
        self.assertEqual(ReaccionArmado.objects.get().tipo, "alto")
        self.client.post(url, {"tipo": "alto"})             # tocar la misma la quita
        self.assertFalse(ReaccionArmado.objects.exists())
        self.client.post(url, {"tipo": "otra"})
        self.assertFalse(ReaccionArmado.objects.exists())

    def test_reaccionar_get_no_permitido(self):
        self.client.force_login(self._usuario())
        r = self.client.get(reverse("armado:reaccionar", args=["polo-basico"]))
        self.assertEqual(r.status_code, 405)

    def test_comentario_con_celular_no_se_publica(self):
        """El celular nunca va en el HTML (Ley 29733): el comentario se rechaza."""
        self.client.force_login(self._usuario())
        url = reverse("armado:comentar", args=["polo-basico"])
        for texto in ["Cobro 2.80, llámame 987 654 321", "Escríbeme al 987654321 para cotizar"]:
            self.client.post(url, {"texto": texto})
        self.assertFalse(ComentarioArmado.objects.exists())

    def test_ficha_dice_si_es_real_o_calculado(self):
        r = self.client.get(reverse("armado:detalle", args=["polo-basico"]))
        self.assertContains(r, "Tarifario real de Lima")
        self.assertContains(r, "Pedido de 1,000 a más")
        self.assertContains(r, "https://wa.me/?text=")
        r = self.client.get(reverse("armado:detalle", args=["jean-clasico"]))
        self.assertContains(r, "Calculado")
        self.assertContains(r, "S/ 0.39 el minuto")            # sale de los datos, no está escrito a mano

    def test_carga_no_borra_operaciones_del_sembrado_que_empiezan_con_t(self):
        """Las operaciones del sembrado cuelgan del polo y las usan otras prendas (p. ej. «tapeta-manga»)."""
        from django.core.management import call_command
        from io import StringIO
        polo = PrendaArmado.objects.get(codigo="polo-basico")
        op = OperacionArmado.objects.create(prenda=polo, codigo="tapeta-manga", nombre="Tapeta de manga", orden=99)
        call_command("cargar_tarifario", stdout=StringIO())
        self.assertTrue(OperacionArmado.objects.filter(pk=op.pk).exists())


class PrendaSiguienteTests(TestCase):
    """Percy 09-12-2026: «no me puedo mover a la siguiente prenda»."""
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command
        from io import StringIO
        for n in ["Polos", "Jeans", "Camisas", "Pantalones", "Poleras y hoodies", "Lencería"]:
            Prenda.objects.get_or_create(nombre=n, defaults={"slug": n.lower().replace(" ", "-")})
        call_command("cargar_tarifario", stdout=StringIO())

    def test_hay_anterior_y_siguiente(self):
        from armado.models import PrendaArmado
        prendas = list(PrendaArmado.objects.filter(activa=True, receta__recetaoperacion__precio__isnull=False).distinct().order_by("orden", "pk"))
        if len(prendas) < 2:
            self.skipTest("sin tarifario cargado")
        html = self.client.get(f"/armado/{prendas[0].codigo}/").content.decode()
        self.assertIn(f'href="/armado/{prendas[1].codigo}/" rel="next"', html)
        self.assertIn(f'href="/armado/{prendas[-1].codigo}/" rel="prev"', html)
