import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.models import PedidoVisto
from cuentas.models import Usuario
from sitio.models import Configuracion


def exportador_sin_central():
    """Carga el exportador con la fuente aislada; no abre servicios reales."""
    ruta = Path(settings.BASE_DIR) / "scripts" / "exportar_hipertex.py"
    spec = importlib.util.spec_from_file_location("exportador_prueba", ruta)
    modulo = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "path", list(sys.path)), mock.patch.dict(sys.modules, {"directorio": object()}):
        spec.loader.exec_module(modulo)
    return modulo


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

    def test_distrito_no_sale_de_los_comentarios(self):
        def detectar(t):
            return next((d for d in ("Carabayllo", "Gamarra", "San Juan de Lurigancho") if d.lower() in t.lower()), "")
        casos = (
            ("Busco taller en el cono sur\nVer más respuestas Soy de San Juan de Lurigancho", "San Juan de Lurigancho", ""),
            ("Busco taller en Carabayllo\nVer más respuestas Estoy en Gamarra", "Gamarra", "Carabayllo"),
            ("Busco taller [Texto de la imagen] Zona Gamarra Responder Carabayllo", "Carabayllo", "Gamarra"),
            ("Busco modista [Texto de la imagen] GRUPO Ana Ruiz • 1 h Cerca a Gamarra", "Gamarra", ""),
            ("BUSCO TALLER EN GAMARRAAAAAA!!!\nVer más respuestas Soy de Carabayllo", "Carabayllo", "Gamarra"),
            ("Busco taller de polos", "Gamarra", "Gamarra"),  # vino de otro dato del aviso, no de un comentario
        )
        for texto, guardado, esperado in casos:
            with self.subTest(texto=texto):
                a = {"encontrado_en": "publicacion", "texto": texto, "distrito": guardado}
                self.assertEqual(self.exportador._distrito_del_cliente(a, detectar), esperado)
                self.assertEqual(self.exportador._distrito_del_cliente(a, None), guardado)

    def test_celular_escrito_con_separaciones(self):
        for texto in ('Wsp:987 654 321', 'al 9 8 7 6 5 4 3 2,1', 'llamar :9/8/7/6/5/4/3/2/1 S/1.200', '+51 987-654-321.',
                      'Inf 98765 4321', 'escribir al WhatsApp 98 76 54 321', '51987654321'):
            with self.subTest(texto=texto):
                self.assertEqual(self.exportador.celulares_en(texto), ['987654321'])
        for texto in ('tallas 94 96 98 100', 'S/ 1,500.00', '9876543210', '3987654321', 'a las 9 10 12 14 16', None):
            with self.subTest(texto=texto):
                self.assertEqual(self.exportador.celulares_en(texto), [])

    def test_pedido_toma_el_celular_de_su_foto(self):
        pedidos = [{'tel': '', 'imagen': 'a.jpg', '_ajenos': set()}, {'tel': '', 'imagen': 'b.jpg', '_ajenos': {'912345678'}},
                   {'tel': '911111111', 'imagen': 'a.jpg', '_ajenos': set()}, {'tel': '', 'imagen': '', '_ajenos': set()}]
        with mock.patch.object(self.exportador, '_leer_fotos', return_value={'a.jpg': '987654321', 'b.jpg': '912345678'}):
            self.assertEqual(self.exportador._completar_pedidos(pedidos), 1)
        self.assertEqual([p['tel'] for p in pedidos], ['987654321', '', '911111111', ''])
        self.assertFalse(any('_ajenos' in p for p in pedidos))

    def test_ficha_no_toma_el_numero_de_un_post_ajeno(self):
        avisos = [{'id': 'propio', 'tipo': 'taller', 'encontrado_en': 'publicacion'},
                  {'id': 'coment', 'tipo': 'taller', 'encontrado_en': 'comentario'}]
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / 'avisos.jsonl'
            ruta.write_text('\n'.join(json.dumps(a) for a in avisos), encoding='utf-8')
            filas = [{'tel': '', 'enlaces': [{'_id': i, 'img': 'a.jpg', 'texto': t}]} for i, t in
                     (('propio', 'Taller de polos'), ('coment', 'Yo hago'), ('propio', 'Venta: 9 1 2 3 4 5 6 7 8'))]
            with mock.patch.object(self.exportador, 'AVISOS', ruta), \
                    mock.patch.object(self.exportador, '_leer_fotos', return_value={'a.jpg': '987654321'}):
                self.assertEqual(self.exportador._completar_fichas(filas), 2)
        self.assertEqual([f['tel'] for f in filas], ['987654321', '', '912345678'])
        self.assertNotIn('_id', json.dumps(filas))

    def test_foto_solo_cuenta_la_zona_del_aviso(self):
        from PIL import Image

        from directorio.fotos_anuncio import texto_del_aviso

        def linea(texto, y):
            return {'t': texto, 'w': [[texto, 20, y, 300, 14]]}
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / 'post.png'
            Image.new('RGB', (420, 600), 'white').save(ruta)
            lineas = [linea('Busco taller 987654321', 120), linea('Me gusta Responder', 400), linea('Yo 912345678', 450)]
            self.assertEqual(texto_del_aviso(ruta, lineas), ['Busco taller 987654321'])

    def test_seleccion_del_celular(self):
        contacto = '987654321'
        repetidos = {contacto: {'a', 'b', 'c', 'd'}}
        casos = (
            ('comentario', 'Busco taller 987654321', set(), {}, ''),
            ('publicacion', 'Busco taller 987654321', set(), repetidos, contacto),
            ('publicacion', 'Busco taller 912345678', set(), {}, '912345678'),
            ('mensaje', 'Necesito taller\n2 h 987654321', {contacto}, repetidos, contacto),
            ('publicacion', 'Ofrezco costura 987654321', {contacto}, {}, ''),
            ('publicacion', 'Busco taller 987654321 o 912345678', set(), {}, contacto),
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
        self.assertContains(respuesta, 'href="https://wa.me/51987654321"')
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
        for wa, facebook, tiktok in ((False, False, False), (True, False, False), (False, True, False),
                                     (False, False, True), (True, True, True)):
            with self.subTest(wa=wa, facebook=facebook, tiktok=tiktok):
                Configuracion.objects.filter(pk=config.pk).update(
                    whatsapp_soporte='955000188' if wa else '',
                    facebook_enlace='https://example.com/facebook' if facebook else '',
                    tiktok_enlace='https://example.com/tiktok' if tiktok else '',
                )
                cache.delete('sitio:config')
                respuesta = self.client.get(self.url)
                for visible, texto in ((wa or facebook or tiktok, 'class="redes-pie"'),
                                       (wa, 'aria-label="WhatsApp de ChambaTex, '),
                                       (facebook, 'aria-label="ChambaTex en Facebook"'),
                                       (tiktok, 'aria-label="ChambaTex en TikTok"')):
                    (self.assertContains if visible else self.assertNotContains)(respuesta, texto)
