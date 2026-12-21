from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.models import PedidoVisto
from cuentas.models import Usuario
from sitio.models import Configuracion
from tests.test_actualizacion_leads import exportador_sin_central


class NumerosDelClienteTests(SimpleTestCase):
    def setUp(self):
        self.exportador = exportador_sin_central()

    def test_publicacion_y_comentarios(self):
        cuerpo = ('Ana Ruiz publicó en GRUPO DE PRUEBA · Ana Ruiz 3 h · '
                  'Busco taller PARA 3 DÍAS, 3 4 días o entrega en 5 días. +51 987-654-321 / 51987654321')
        for encabezado in ('Ver más respuestas', 'María de la Cruz 2 días', 'Luis del Río 1 sem', '15min', '4 h'):
            with self.subTest(encabezado=encabezado):
                self.assertEqual(self.exportador._numeros_del_cliente(f'{cuerpo}\n{encabezado} 912.345.678'),
                                 (['987654321'], {'912345678'}))

    def test_afiche_y_comentarios(self):
        for encabezado in ('Más relevantes', 'Más recientes', 'Responder', 'Compartir', 'Comentar', 'Ana · 1 h'):
            with self.subTest(encabezado=encabezado):
                texto = f'Busco taller [Texto de la imagen] +51 987 654 321\n{encabezado} 912345678'
                self.assertEqual(self.exportador._numeros_del_cliente(texto), (['987654321'], {'912345678'}))

    def test_cabecera_del_post_con_nombre_corto_o_solo_hora(self):
        for cabecera in ('Ana 3 h · ', '3 h · ',
                         '5 h, hace 5 horas, ver publicación viernes, 18 de diciembre de 2026 a las 4:23 pm · '):
            with self.subTest(cabecera=cabecera):
                texto = f'{cabecera}Busco taller 987654321\nRosa Ruiz 120 min 912345678'
                self.assertEqual(self.exportador._numeros_del_cliente(texto), (['987654321'], {'912345678'}))

    def test_prioriza_cuerpo_y_excluye_comentarios_de_ambas_secciones(self):
        texto = ('Busco taller 987654321 y 923456789\nVer más respuestas 987654321\n'
                 '[Texto de la imagen] 912345678\nResponder 923456789')
        self.assertEqual(self.exportador._numeros_del_cliente(texto), ([], {'987654321', '923456789'}))
        self.assertEqual(self.exportador._numeros_del_cliente('987654321 [Texto de la imagen] 912345678'),
                         (['987654321'], set()))

    def test_mensaje_completo_y_limites_del_celular(self):
        texto = '987654321 en 12 h Responder 912345678 [Texto de la imagen] 99123456789'
        self.assertEqual(self.exportador._numeros_del_cliente(texto, es_mensaje=True),
                         (['987654321', '912345678'], set()))

    def test_cantidad_con_mil_docenas_y_en_palabras(self):
        """Percy 21-12-2026: el lead decía «10 mil» y la ficha mostraba 10."""
        casos = (
            ('10 mil polos', 'BUSCO TALLER 10 MIL POLOS', 10000),
            ('100 docenas', 'boxers 100 docenas semanal', 1200),
            ('1,200 prendas', '', 1200),
            ('300 prendas, por modelo', '', 300),
            ('500 blusas, 500 camisas', '', 1000),
            ('', 'Se necesita taller para dos mil polos básicos', 2000),
            ('', 'Busco taller para mil polos de niña', 1000),
            ('', 'Tengo 2 mil shores para confeccionar', 2000),
            ('', 'mil disculpas por la hora, necesito taller', None),
            ('', 'Pago 2 mil soles por el corte', None),
            ('', 'Busco taller\nVer más respuestas Hago 5 mil polos', None),
            ('por mayor', 'Busco taller', None),
        )
        for campo, texto, esperado in casos:
            with self.subTest(campo=campo, texto=texto):
                self.assertEqual(self.exportador._unidades_pedido(campo, texto), esperado)

    def test_seleccion_del_celular(self):
        contacto = '987654321'
        repetidos = {contacto: {'a', 'b', 'c', 'd'}}
        casos = (
            ('comentario', 'Busco taller 987654321', set(), {}, ''),
            ('publicacion', 'Busco taller 987654321', set(), repetidos, contacto),
            ('publicacion', 'Busco taller 912345678', set(), {}, '912345678'),
            ('mensaje', 'Necesito taller\n2 h 987654321', {contacto}, repetidos, contacto),
            ('publicacion', 'Ofrezco costura 987654321', {contacto}, {}, ''),
            ('publicacion', 'Busco taller 987654321 o 912345678', set(), {}, ''),
            ('publicacion', 'Busco taller\nVer más respuestas 987654321', set(), {}, ''),
            ('publicacion', 'Busco taller', {contacto}, {}, ''),
            ('publicacion', 'Busco taller', set(), repetidos, ''),
            ('publicacion', 'Busco taller', set(), {contacto: {'a', 'b', 'c'}}, contacto),
        )
        for encontrado, texto, otros, pedidos, esperado in casos:
            with self.subTest(encontrado=encontrado, texto=texto):
                aviso = {'encontrado_en': encontrado, 'texto': texto}
                self.assertEqual(self.exportador._tel_del_cliente(aviso, contacto, otros, pedidos), esperado)


class CelularYRedesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.pedido = PedidoVisto.objects.create(ref='pedido-prueba', prendas='polos', publicado=timezone.now(),
                                                 whatsapp='987654321', enlace='https://example.com/publicacion')
        self.url = f'/avisos/pedido/{self.pedido.pk}/'

    def test_equipo_ve_celular_y_puede_copiarlo(self):
        self.client.force_login(Usuario.objects.create_user('955000199', 'Equipo', is_staff=True))
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Celular del cliente')
        self.assertContains(respuesta, 'href="tel:+51987654321"')
        self.assertContains(respuesta, '987 654 321')
        self.assertContains(respuesta, 'data-copiar="987654321"')
        self.assertContains(respuesta, 'aria-label="Copiar celular del cliente"')

    def test_visitante_y_taller_no_ven_el_celular(self):
        for usuario in (None, Usuario.objects.create_user('955000171', 'Taller', rol='taller', celular_verificado=True)):
            if usuario:
                self.client.force_login(usuario)
            respuesta = self.client.get(self.url)
            for texto in ('987654321', '987 654 321', 'Celular del cliente'):
                self.assertNotContains(respuesta, texto)

    def test_equipo_ve_aviso_si_falta_celular(self):
        self.pedido.whatsapp = ''
        self.pedido.save(update_fields=['whatsapp'])
        self.client.force_login(Usuario.objects.create_user('955000199', 'Equipo', is_staff=True))
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'No está claro en su publicación')
        self.assertContains(respuesta, f'href="{self.pedido.enlace}"')
        self.assertNotContains(respuesta, 'Copiar celular del cliente')

    def test_pie_con_y_sin_enlaces(self):
        config = Configuracion.actual()
        for facebook, tiktok in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(facebook=facebook, tiktok=tiktok):
                Configuracion.objects.filter(pk=config.pk).update(
                    facebook_enlace='https://example.com/facebook' if facebook else '',
                    tiktok_enlace='https://example.com/tiktok' if tiktok else '',
                )
                cache.delete('sitio:config')
                respuesta = self.client.get(self.url)
                for visible, texto in ((facebook or tiktok, 'class="redes-pie"'),
                                       (facebook, 'aria-label="ChambaTex en Facebook"'),
                                       (tiktok, 'aria-label="ChambaTex en TikTok"')):
                    (self.assertContains if visible else self.assertNotContains)(respuesta, texto)
