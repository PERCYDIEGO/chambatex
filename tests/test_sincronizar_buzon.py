from contextlib import nullcontext
import hashlib
import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from avisos.models import Aviso, PedidoVisto
from directorio.maquinas import items_compra, items_venta
from directorio.models import Perfil
from directorio import fotos_anuncio
from sitio.models import RecepcionBuzon
from sitio.buzon_consumidor import avisar_si_hay_perdida, completar_fotos, limpiar_captura, reponer, revisar_salud, sincronizar


class ColaBuzonTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta = Path(self.tmp.name) / 'buzon.jsonl'
        self.destino = {'id': 'destino-prueba', 'nichos': ['nicho-prueba'], 'tipos': {
            'cliente': {'clase': 'pedido', 'dias': 14},
            'servicio': {'clase': 'aviso', 'ficha': 'proveedor', 'aviso': 'servicio', 'dias': 14}}}

    def escribir(self, n):
        filas = [{'id': str(i), 'nicho': 'nicho-prueba', 'tipo': 'servicio',
                  'texto': 'Ofrezco servicio de bordado para polos en Lima, entregas puntuales.',
                  'capturado': timezone.now().isoformat()} for i in range(n)]
        self.ruta.write_text(''.join(json.dumps(f)+'\n' for f in filas), encoding='utf-8')
        return filas

    def test_avanza_mas_alla_de_cincuenta_y_no_repite_confirmadas(self):
        self.escribir(65)
        with patch('sitio.buzon_consumidor.importar', return_value=('aviso', 123)) as importar:
            a = sincronizar(self.destino, self.ruta, limite=50)
            b = sincronizar(self.destino, self.ruta, limite=50)
            c = sincronizar(self.destino, self.ruta, limite=50)
        self.assertEqual([a['confirmadas'], b['confirmadas'], c['procesadas']], [50, 15, 0])
        self.assertEqual(importar.call_count, 65)

    def test_error_reintentable_no_bloquea_otras_filas(self):
        self.escribir(2)
        with patch('sitio.buzon_consumidor.importar', side_effect=RuntimeError('temporal')):
            self.assertEqual(sincronizar(self.destino, self.ruta, limite=1)['errores'], 1)
        with patch('sitio.buzon_consumidor.importar', return_value=('aviso', 1)):
            sincronizar(self.destino, self.ruta, limite=1)
        self.assertEqual(RecepcionBuzon.objects.get(origen_id='1').estado, 'confirmada')
        self.assertEqual(RecepcionBuzon.objects.get(origen_id='0').estado, 'error')

    def test_mapeo_real_crea_aviso_limpio_una_sola_vez(self):
        self.escribir(1)
        a = sincronizar(self.destino, self.ruta)
        self.assertEqual(a['errores'], 0)
        self.assertEqual(a['confirmadas'], 1)
        self.assertEqual(Aviso.objects.get().tipo, 'servicio')
        sincronizar(self.destino, self.ruta)
        self.assertEqual(Aviso.objects.count(), 1)

    def test_cliente_no_publica_texto_nombre_ni_telefono(self):
        filas = self.escribir(1)
        filas[0].update(tipo='cliente', prendas='polos', cantidad='100', contacto='999888777',
                        encontrado_en='mensaje', texto='Soy Persona Privada y busco taller. Mi numero 999888777')
        self.ruta.write_text(json.dumps(filas[0])+'\n', encoding='utf-8')
        r = sincronizar(self.destino, self.ruta)
        self.assertEqual(r['confirmadas'], 1)
        pedido = PedidoVisto.objects.get()
        self.assertEqual(pedido.prendas, 'polos')
        self.assertEqual(pedido.cantidad, 100)
        self.assertEqual(Aviso.objects.count(), 0)

    def test_tipo_sin_regla_no_se_confunde_con_duplicado(self):
        filas = self.escribir(1)
        filas[0]['tipo'] = 'sin-regla'
        self.ruta.write_text(json.dumps(filas[0])+'\n', encoding='utf-8')
        r = sincronizar(self.destino, self.ruta)
        self.assertEqual(r['descartadas'], 1)
        self.assertEqual(RecepcionBuzon.objects.get().detalle, 'tipo_sin_regla_en_destino')

    def test_otro_nicho_no_se_importa(self):
        self.escribir(1)
        self.destino['nichos'] = ['otro']
        self.assertEqual(sincronizar(self.destino, self.ruta)['procesadas'], 0)


class CompraMaquinaTests(TestCase):
    """Percy 22-12-2026: quien compra máquinas sale en Avisos, sin ficha de tienda, y se contacta por su publicación."""
    TEXTO = 'COMPRO MÁQUINAS DE COSER INDUSTRIALES de todas las marcas, recubridoras, tapeteras, multiagujas 988 877 766'

    def importar(self, *filas):
        destino = {'id': 'destino-prueba', 'nichos': ['n'], 'tipos': {
            'compra_maquina': {'clase': 'aviso', 'aviso': 'compra', 'categoria': 'maquina', 'dias': 30}}}
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / 'b.jsonl'
            ruta.write_text(''.join(json.dumps({'nicho': 'n', 'tipo': 'compra_maquina', 'contacto': '988877766',
                                                'capturado': timezone.now().isoformat(), **f}) + '\n' for f in filas), encoding='utf-8')
            return sincronizar(destino, ruta)

    def fila(self, n, texto=None):
        return {'id': str(n), 'texto': texto or self.TEXTO, 'url': f'https://www.facebook.com/groups/{n}/posts/{n}/'}

    def test_un_aviso_sin_ficha_aunque_lo_pegue_en_varios_grupos(self):
        self.assertEqual(self.importar(self.fila(1), self.fila(2))['confirmadas'], 2)
        a = Aviso.objects.get()
        self.assertEqual((a.tipo, a.categoria, a.perfil, a.tipo_maquina, a.titulo),
                         ('compra', 'maquina', None, None, 'Compra máquinas de coser'))
        self.assertFalse(Perfil.objects.exists())
        self.assertEqual([i.aviso for i in items_compra('maquina')], [a])
        self.assertEqual(items_venta('maquina'), [])

    def test_se_ve_en_la_web_sin_celular_y_con_su_publicacion(self):
        self.importar(self.fila(1))
        for url in ('/avisos/?tipo=compra', f'/avisos/{Aviso.objects.get().pk}/'):
            html = self.client.get(url).content.decode()
            self.assertIn('https://www.facebook.com/groups/1/posts/1/', html)
            self.assertIn('Comprador', html)
            self.assertNotIn('Ver taller', html)
            self.assertNotRegex(html, r'988\W?877\W?766')

    def test_si_nombra_una_sola_maquina_el_titulo_la_dice(self):
        self.importar(self.fila(1, 'Busco comprar máquina recta Juki usada en buen estado para mi taller'))
        a = Aviso.objects.get()
        self.assertEqual((a.titulo, a.marca), ('Busca comprar: Recta Juki', 'Juki'))
        self.assertIsNotNone(a.tipo_maquina)

    def test_sin_enlace_no_entra_y_lo_oculto_no_vuelve(self):
        self.assertEqual(self.importar({'id': '9', 'texto': self.TEXTO})['descartadas'], 1)
        self.importar(self.fila(1))
        Aviso.objects.update(estado=Aviso.Estado.OCULTO)
        self.importar(self.fila(3))
        self.assertEqual(Aviso.objects.get().estado, Aviso.Estado.OCULTO)

    def test_un_aviso_cuya_ficha_se_borro_sigue_sin_mostrarse(self):
        self.importar(self.fila(1))
        Aviso.objects.update(origen_ref='hxl:abc')
        self.assertFalse(Aviso.vigentes().exists())


class RopaPorMayorTests(TestCase):
    """Percy 22-12-2026: quien vende o compra ropa por mayor sale en Avisos sin ficha."""

    def importar(self, *filas):
        regla = {'clase': 'aviso', 'categoria': 'ropa', 'dias': 14}
        destino = {'id': 'destino-prueba', 'nichos': ['n'], 'tipos': {
            'venta_ropa': {**regla, 'aviso': 'venta'}, 'compra_ropa': {**regla, 'aviso': 'compra'}}}
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / 'b.jsonl'
            ruta.write_text(''.join(json.dumps({'id': str(n), 'nicho': 'n', 'contacto': '988877766',
                                                'url': f'https://www.facebook.com/groups/{n}/posts/{n}/',
                                                'capturado': timezone.now().isoformat(), **f}) + '\n'
                                    for n, f in enumerate(filas, 1)), encoding='utf-8')
            return sincronizar(destino, ruta)

    def test_venta_y_compra_quedan_en_ropa_y_no_en_maquinas_ni_insumos(self):
        self.importar({'tipo': 'venta_ropa', 'texto': 'Vendemos polos y buzos por mayor en Gamarra, precio por docena 988 877 766',
                       'prendas': 'polos, buzos, deportiva'},
                      {'tipo': 'compra_ropa', 'texto': 'Compro ropa por mayor para mi tienda, pago al contado'})
        self.assertEqual(set(Aviso.vigentes().values_list('tipo', 'categoria', 'titulo')),
                         {('venta', 'ropa', 'Vende polos y buzos por mayor'), ('compra', 'ropa', 'Busca comprar ropa por mayor')})
        self.assertFalse(Perfil.objects.exists())
        for categoria in ('maquina', 'insumo'):
            self.assertEqual([*items_venta(categoria), *items_compra(categoria)], [])
        html = self.client.get('/avisos/?tipo=venta&categoria=ropa').content.decode()
        self.assertIn('Vende polos y buzos por mayor', html)
        self.assertNotRegex(html, r'988\W?877\W?766')

    def test_sin_enlace_no_entra(self):
        self.assertEqual(self.importar({'tipo': 'venta_ropa', 'texto': 'Vendemos polos por mayor en Gamarra', 'url': ''})['descartadas'], 1)


class LeadsPerdidosTests(TestCase):
    """Percy 23-12-2026: del 19 al 22-12 los leads llegaban y se descartaban casi todos sin que nadie se enterara."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ruta = Path(tmp.name) / 'b.jsonl'
        aviso = {'clase': 'aviso', 'dias': 14}
        self.destino = {'id': 'destino-prueba', 'nichos': ['n'], 'tipos': {
            'cliente': {'clase': 'pedido', 'dias': 14},
            'taller': {**aviso, 'ficha': 'taller', 'aviso': 'servicio'},
            'personal': {**aviso, 'ficha': 'personal', 'aviso': 'personal', 'dias': 30}}}

    def escribir(self, *filas):
        base = {'nicho': 'n', 'contacto': '', 'encontrado_en': 'publicacion', 'capturado': timezone.now().isoformat()}
        self.ruta.write_text(''.join(json.dumps({**base, 'id': str(n), 'url': f'https://www.facebook.com/groups/{n}/posts/{n}/', **f})
                                     + '\n' for n, f in enumerate(filas, 1)), encoding='utf-8')

    def test_cliente_sin_prendas_del_lector_se_publica(self):
        self.escribir({'tipo': 'cliente', 'texto': 'Algún taller disponible para ensamblar 350 shorts'},
                      {'tipo': 'cliente', 'texto': 'Necesito taller para la confección de ponchos para coro'})
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 2)
        self.assertEqual(set(PedidoVisto.objects.values_list('prendas', 'cantidad')), {('shorts', 350), ('confección', None)})

    def test_quien_contrata_sale_en_personal_y_repetido_es_uno(self):
        texto = 'Se busca costurera con experiencia en remalladora para taller en Gamarra, pago semanal'
        self.escribir({'tipo': 'taller', 'texto': texto}, {'tipo': 'taller', 'texto': texto},
                      {'tipo': 'taller', 'texto': 'Taller de confección ofrece servicio de armado de polos y buzos'})
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 3)
        self.assertEqual(sorted(Aviso.objects.values_list('tipo', flat=True)), ['personal', 'servicio'])

    def test_limpia_lo_que_pega_la_captura(self):
        anuncio = 'SE NECESITA OPERARIAS para taller'
        for crudo in (f'bKcPNsb.com\nLuis\n[Texto de la imagen] {anuncio}', f'[Texto de la imagen] {anuncio}',
                      f'{anuncio} rvQlLpC.com Luis {anuncio}', f'SVbIXk.com Diego {anuncio}', f'SVbIXk.com {anuncio}',
                      'm.me\nFotos de la publicación de ANA 23 h, hace 23 horas, ver publicación\nlunes, 21 de diciembre '
                      f'de 2026 a las 10:22\u202fam ·\n{anuncio}'):
            self.assertEqual(limpiar_captura(crudo)[0], anuncio)
        for normal in ('Escríbeme a taller@gmail.com para polos', 'Polos en mitienda.com por mayor'):
            self.assertEqual(limpiar_captura(normal)[0], normal)

    def test_ficha_oculta_por_la_carga_se_reactiva_y_la_del_equipo_no(self):
        fila = {'tipo': 'taller', 'contacto': '988877766', 'texto': 'Taller de confección ofrece armado de polos 988877766'}
        self.escribir(fila)
        sincronizar(self.destino, self.ruta)
        for motivo, esperado in (('sin_datos', 'confirmadas'), ('quitar', 'descartadas'), ('', 'descartadas')):
            Aviso.objects.all().delete()
            RecepcionBuzon.objects.all().delete()
            Perfil.objects.update(activo=False, oculto_por=motivo)
            self.assertEqual(sincronizar(self.destino, self.ruta)[esperado], 1, motivo)

    def test_sin_las_reglas_del_monitor_queda_para_reintentar(self):
        self.escribir({'tipo': 'cliente', 'texto': 'Busco taller para polos'})
        with patch('sitio.buzon_consumidor.detalles_monitor', side_effect=FileNotFoundError):
            self.assertEqual(sincronizar(self.destino, self.ruta)['errores'], 1)
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 1)

    def test_reponer_reabre_lo_perdido_y_corrige_el_personal(self):
        self.escribir({'tipo': 'cliente', 'texto': 'Busco taller para polos'},
                      {'tipo': 'taller', 'texto': 'Se busca costurera para taller en Gamarra'})
        malo = Aviso.objects.create(tipo='servicio', origen=Aviso.Origen.IMPORTADO, origen_ref='x', titulo='t', detalle='d',
                                    vence=timezone.now() + timezone.timedelta(days=9), estado=Aviso.Estado.ACTIVO)
        RecepcionBuzon.objects.create(destino='destino-prueba', origen_id='1', estado='descartada', detalle='pedido_sin_prenda')
        RecepcionBuzon.objects.create(destino='destino-prueba', origen_id='2', estado='confirmada', tipo_objeto='aviso', objeto_id=malo.pk)
        self.assertEqual(reponer(self.destino, self.ruta)['leads_por_reabrir'], 2)
        self.assertEqual(sincronizar(self.destino, self.ruta)['procesadas'], 0)  # contar no cambia nada
        reponer(self.destino, self.ruta, aplicar=True)
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 2)
        malo.refresh_from_db()
        self.assertEqual(malo.estado, Aviso.Estado.OCULTO)
        self.assertEqual(PedidoVisto.objects.count(), 1)
        self.assertEqual(Aviso.objects.filter(tipo='personal', estado=Aviso.Estado.ACTIVO).count(), 1)

    def test_personal_repuesto_no_se_queda_en_su_aviso_viejo_oculto(self):
        self.escribir({'tipo': 'taller', 'texto': 'Se busca costurera para taller en Gamarra'})
        with patch('sitio.buzon_consumidor.completar', side_effect=lambda d: d):  # como salía antes del 23-12
            sincronizar(self.destino, self.ruta)
        malo = Aviso.objects.get(tipo='servicio')
        malo.estado = Aviso.Estado.OCULTO
        malo.save()
        RecepcionBuzon.objects.update(actualizado=timezone.datetime.fromisoformat('2026-12-22T10:00:00-05:00'))
        self.assertEqual(reponer(self.destino, self.ruta)['leads_por_reabrir'], 0)  # lo ocultó el equipo
        RecepcionBuzon.objects.update(actualizado=timezone.now())
        self.assertEqual(reponer(self.destino, self.ruta, aplicar=True)['leads_por_reabrir'], 1)
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 1)
        self.assertEqual(Aviso.vigentes().filter(tipo='personal').count(), 1)
        self.assertEqual(reponer(self.destino, self.ruta)['leads_por_reabrir'], 0)

    def test_lead_repuesto_enciende_la_ficha_que_apago_la_carga(self):
        self.escribir({'tipo': 'taller', 'texto': 'Taller de confección ofrece armado de polos y buzos'})
        sincronizar(self.destino, self.ruta)
        for motivo, activa in (('sync', True), ('quitar', False)):
            RecepcionBuzon.objects.update(estado='pendiente', tipo_objeto='', objeto_id=None)
            Perfil.objects.update(activo=False, oculto_por=motivo)
            sincronizar(self.destino, self.ruta)
            self.assertEqual(Perfil.objects.get().activo, activa, motivo)

    def test_copia_sin_ficha_no_tapa_el_aviso(self):
        self.escribir({'tipo': 'taller', 'texto': 'Taller de confección ofrece armado de polos y buzos'})
        copia = Aviso.objects.create(tipo='servicio', origen=Aviso.Origen.IMPORTADO, origen_ref='hxl:vieja', titulo='t', detalle='d',
                                     enlace='https://www.facebook.com/groups/1/posts/1/', estado=Aviso.Estado.ACTIVO,
                                     vence=timezone.now() + timezone.timedelta(days=9))
        RecepcionBuzon.objects.create(destino='destino-prueba', origen_id='1', estado='confirmada', tipo_objeto='aviso', objeto_id=copia.pk)
        self.assertEqual(Aviso.vigentes().count(), 0)
        self.assertEqual(reponer(self.destino, self.ruta, aplicar=True)['leads_por_reabrir'], 1)
        sincronizar(self.destino, self.ruta)
        self.assertEqual(Aviso.vigentes().count(), 1)
        self.assertFalse(Aviso.objects.filter(pk=copia.pk).exists())

    def test_la_carga_de_fichas_no_apaga_las_del_buzon(self):
        from directorio.management.commands.importar_hipertex import fichas_del_buzon
        self.escribir({'tipo': 'taller', 'texto': 'Taller de confección ofrece armado de polos y buzos'})
        sincronizar(self.destino, self.ruta)
        ficha = Perfil.objects.get()
        self.assertEqual([f['perfil_id'] for f in fichas_del_buzon()], [ficha.pk])
        Perfil.objects.update(activo=False, oculto_por='sync')
        self.assertEqual(reponer(self.destino, self.ruta, aplicar=True)['fichas_por_encender'], 1)
        self.assertEqual(Aviso.vigentes().count(), 1)

    def test_la_carga_de_fichas_no_borra_telefono_ni_prendas_del_buzon(self):
        from directorio.management.commands.importar_hipertex import ref_privada
        from directorio.models import Prenda
        polos = Prenda.objects.get_or_create(nombre='Polos', defaults={'slug': 'polos'})[0]
        self.escribir({'tipo': 'taller', 'texto': 'Taller de confección ofrece armado de polos y buzos'})
        sincronizar(self.destino, self.ruta)
        buzon = Perfil.objects.get()
        otra = Perfil.objects.create(tipo='taller', nombre='Otra', origen=Perfil.Origen.IMPORTADO)
        for n, ficha in enumerate((buzon, otra)):
            ficha.prendas.add(polos)
            Perfil.objects.filter(pk=ficha.pk).update(whatsapp_anuncio='900000001', celular_huella=f'h{n}',
                                                      origen_ref=ref_privada(f'hipertex:taller:c{n}'))
        archivo = self.ruta.with_name('fuentes.json')
        archivo.write_text(json.dumps([{'tipo': 'taller', 'clave': f'c{n}', 'tel': '', 'prendas': [],
                                        'servicios': []} for n in range(2)]), encoding='utf-8')
        call_command('importar_hipertex', archivo=str(archivo), stdout=StringIO())
        buzon.refresh_from_db(), otra.refresh_from_db()
        self.assertEqual((buzon.whatsapp_anuncio, buzon.celular_huella), ('900000001', 'h0'))
        self.assertIn(polos, buzon.prendas.all())
        self.assertEqual((otra.whatsapp_anuncio, otra.celular_huella, otra.prendas.count()), ('', '', 0))

    def test_freno_avisa_una_vez_al_dia(self):
        self.escribir(*[{'tipo': 'cliente', 'texto': 'x'}] * 6)
        for n in range(1, 7):
            RecepcionBuzon.objects.create(destino='destino-prueba', origen_id=str(n), estado='descartada', detalle='pedido_sin_prenda')
        self.assertIn('cliente: 6 de 6', revisar_salud(self.destino, self.ruta)[0])
        (self.ruta.parent / 'datos').mkdir()
        with self.settings(BASE_DIR=self.ruta.parent), patch.dict('os.environ', {'DATABASE_URL': 'x'}), \
                patch('sitio.notificaciones.avisar_telegram', return_value=True) as avisar:
            avisar_si_hay_perdida(self.destino, self.ruta)
            avisar_si_hay_perdida(self.destino, self.ruta)
        self.assertEqual(avisar.call_count, 1)
        RecepcionBuzon.objects.update(estado='confirmada')
        self.assertEqual(revisar_salud(self.destino, self.ruta), [])
        self.escribir({'tipo': 'cliente', 'texto': 'x', 'capturado': '2026-01-01T00:00:00-05:00'})
        self.assertIn('no llegó ningún lead', revisar_salud(self.destino, self.ruta)[0])


OCR_REAL = fotos_anuncio.ocr_cajas  # las pruebas de fotos lo reemplazan


class FotosBuzonTests(TestCase):
    """24-12-2026: el aviso salía sin la foto que el buscador sí había guardado."""
    URL = 'https://www.facebook.com/groups/1/posts/2/'

    def setUp(self):
        from directorio.management.commands import importar_hipertex as H
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.nombre = hashlib.sha1(self.URL.rstrip('/').encode()).hexdigest()[:16] + '.jpg'
        self.foto = f'anuncios/{self.nombre[:16]}.webp'
        Image.new('RGB', (400, 400), 'white').save(self.dir / self.nombre)
        for attr, valor in (('MINIATURAS', self.dir), ('_REHECHAS', {}), ('_HUELLAS', {})):
            p = patch.object(H, attr, valor)
            p.start()
            self.addCleanup(p.stop)
        p = patch('directorio.fotos_anuncio._ruta_rechazadas', return_value=self.dir / 'rechazadas.txt')
        p.start()
        self.addCleanup(p.stop)
        p = patch('directorio.fotos_anuncio.ocr_cajas', side_effect=lambda rutas, **k: {r: [] for r in rutas})
        self.ocr = p.start()
        self.addCleanup(p.stop)
        p = patch.object(H, 'subir_foto', side_effect=lambda n, cajas=None: self.foto if cajas is not None else '')
        self.subir = p.start()
        self.addCleanup(p.stop)
        self.ruta = self.dir / 'buzon.jsonl'
        self.destino = {'id': 'd', 'nichos': ['n'], 'tipos': {
            'servicio': {'clase': 'aviso', 'ficha': 'proveedor', 'aviso': 'servicio', 'dias': 14}}}

    def cargar(self, con_foto=False, **extra):
        self.ruta.write_text(json.dumps({'id': '1', 'nicho': 'n', 'tipo': 'servicio', 'url': self.URL,
            'encontrado_en': 'publicacion', 'texto': 'Ofrezco servicio de bordado para polos en Lima, entregas puntuales.',
            'capturado': timezone.now().isoformat(), **extra}) + '\n', encoding='utf-8')
        with nullcontext() if con_foto else patch('sitio.buzon_consumidor.fotos_del_lote', return_value={}):
            self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 1)
        return Aviso.objects.get()

    def test_el_lead_nace_con_su_foto(self):
        aviso = self.cargar(con_foto=True)
        self.assertEqual(aviso.foto, self.foto)
        self.assertEqual(aviso.perfil.enlaces[0]['img'], self.foto)
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        Aviso.objects.update(foto='')  # la quitó el equipo: no vuelve
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)

    def test_la_ficha_que_llega_sin_foto_no_borra_la_del_buzon(self):
        aviso = self.cargar(con_foto=True)
        perfil = aviso.perfil
        perfil.enlaces[0]['img'] = ''
        perfil.save()
        call_command('importar_avisos_leads', dias=30, stdout=StringIO())
        self.assertEqual(set(Aviso.objects.values_list('foto', flat=True)), {self.foto})
        with patch('avisos.management.commands.importar_avisos_leads.fotos_bloqueadas', return_value={self.foto}):
            call_command('importar_avisos_leads', dias=30, stdout=StringIO())
        self.assertEqual(set(Aviso.objects.values_list('foto', flat=True)), {''})

    def test_foto_de_whatsapp_por_id_y_nunca_la_captura_de_pantalla(self):
        from sitio.buzon_consumidor import archivo_foto
        dato = {'id': 'w1', 'red': 'whatsapp', 'url': '', 'encontrado_en': 'mensaje'}
        clave = hashlib.sha1(b'whatsapp:w1').hexdigest()[:16]
        (self.dir / f'{clave}.png').write_bytes(b'x')
        self.assertEqual(archivo_foto(dato, self.dir), '')
        (self.dir / f'{clave}.jpg').write_bytes(b'x')
        self.assertEqual(archivo_foto(dato, self.dir), f'{clave}.jpg')

    def test_si_la_foto_falla_el_lead_entra_y_se_reintenta(self):
        with patch('sitio.buzon_consumidor.preparar_fotos', side_effect=RuntimeError):
            self.assertEqual(self.cargar(con_foto=True).foto, '')
        self.assertEqual(completar_fotos(self.destino, self.ruta), 1)

    def test_el_lead_con_celular_en_la_foto_entra_sin_ella(self):
        linea = {'t': '907 502 789', 'w': [['907502789', 0, 5, 9, 9]]}
        self.ocr.side_effect = lambda rutas, **k: {r: [linea] for r in rutas}
        self.assertEqual(self.cargar(con_foto=True).foto, '')
        self.assertTrue(fotos_anuncio.rechazada(self.dir / self.nombre))

    def test_pone_foto_y_la_carga_de_fichas_no_la_borra(self):
        aviso = self.cargar()
        self.assertEqual(aviso.foto, '')
        self.assertEqual(completar_fotos(self.destino, self.ruta), 1)
        aviso.refresh_from_db()
        self.assertEqual(aviso.foto, self.foto)
        self.assertEqual(aviso.perfil.enlaces[0]['img'], self.foto)
        call_command('importar_avisos_leads', dias=30, stdout=StringIO())
        self.assertEqual(set(Aviso.objects.values_list('foto', flat=True)), {self.foto})
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)

    def test_no_toca_ocultos_ni_fotos_bloqueadas_ni_comentarios(self):
        self.cargar()
        with patch('avisos.management.commands.importar_avisos_leads.fotos_bloqueadas', return_value={self.foto}):
            self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        Aviso.objects.update(estado=Aviso.Estado.OCULTO)
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        Aviso.objects.update(estado=Aviso.Estado.ACTIVO)
        dato = json.loads(self.ruta.read_text(encoding='utf-8'))
        self.ruta.write_text(json.dumps({**dato, 'encontrado_en': 'comentario'}) + '\n', encoding='utf-8')
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        self.ocr.assert_not_called()

    def test_en_la_nube_sin_claves_del_storage_no_guarda_rutas_rotas(self):
        aviso = self.cargar()
        with patch('sitio.buzon_consumidor.connection') as conexion:
            conexion.vendor = 'postgresql'
            with self.assertRaises(ImproperlyConfigured):
                completar_fotos(self.destino, self.ruta)
        aviso.refresh_from_db()
        self.assertEqual(aviso.foto, '')

    def test_una_foto_rechazada_no_repite_el_ocr(self):
        from directorio.management.commands import importar_hipertex as H
        self.cargar()
        H._HUELLAS[self.nombre] = H._md5(self.dir / self.nombre)
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        self.ocr.assert_not_called()

    def test_no_publica_si_un_canal_de_color_muestra_celular_correo_o_curriculum(self):
        from directorio.fotos_anuncio import limpiar, rechazada
        aviso = self.cargar()
        for texto in ('907 502 789', 'CV a ana.perez@correo.pe', 'RESUMEN PROFESIONAL', 'CURRICULUM VITAE',
                      'Hoja de vida', 'EXPERIENCIA LABORAL'):
            (self.dir / 'rechazadas.txt').unlink(missing_ok=True)
            linea = {'t': texto, 'w': [[p, 10 * i, 5, 9, 9] for i, p in enumerate(texto.split())]}
            # solo la copia del canal rojo («_1.png») lo deja leer
            self.ocr.side_effect = lambda rutas, **k: {r: [linea] if r.endswith('_1.png') else [] for r in rutas}
            with self.subTest(texto):
                self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
                aviso.refresh_from_db()
                self.assertEqual((aviso.foto, aviso.estado), ('', Aviso.Estado.ACTIVO))
                self.assertTrue(rechazada(self.dir / self.nombre))
                self.assertIsNone(limpiar(self.dir / self.nombre, []))  # tampoco por otro importador
        self.subir.assert_not_called()

    def test_si_la_segunda_revision_no_corre_no_publica(self):
        self.cargar()
        self.ocr.side_effect = lambda rutas, **k: {} if rutas[0].endswith('_0.png') else {r: [] for r in rutas}
        with self.assertRaises(RuntimeError):
            completar_fotos(self.destino, self.ruta)
        self.subir.assert_not_called()

    def test_revisa_la_que_ya_publico_otro_importador(self):
        aviso = self.cargar()
        linea = {'t': '907 502 789', 'w': [['907502789', 0, 5, 9, 9]]}
        self.ocr.side_effect = lambda rutas, **k: {r: [linea] for r in rutas}
        with patch('directorio.management.commands.importar_hipertex.foto_publicada', return_value=True), \
                patch('sitio.buzon_consumidor.default_storage.open', side_effect=lambda n: (self.dir / self.nombre).open('rb')):
            self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        aviso.refresh_from_db()
        self.assertEqual(aviso.foto, '')

    def test_no_repone_la_foto_que_quito_el_equipo(self):
        self.cargar()
        self.assertEqual(completar_fotos(self.destino, self.ruta), 1)
        Aviso.objects.update(foto='')
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)

    def test_no_toca_lo_que_se_reclamo_u_oculto_durante_el_ocr(self):
        from cuentas.models import Usuario
        dueno = Usuario.objects.create(celular='51911111111', nombre='D')
        aviso = self.cargar()
        for cambio in (lambda: Aviso.objects.update(estado=Aviso.Estado.OCULTO), lambda: Perfil.objects.update(dueno=dueno)):
            Aviso.objects.update(estado=Aviso.Estado.ACTIVO)
            self.subir.side_effect = lambda n, cajas=None: (cambio(), self.foto)[1]
            self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
            aviso.refresh_from_db()
            self.assertEqual(aviso.foto, '')

    def test_sin_motor_de_ocr_nada_cuenta_como_leido(self):
        from directorio import fotos_anuncio as F
        sin_motor = F.SCRIPT.replace('[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()', '$null')
        self.assertNotEqual(sin_motor, F.SCRIPT)
        self.enterContext(patch.object(F, 'SCRIPT', sin_motor))
        self.assertEqual(OCR_REAL([str(self.dir / self.nombre)]), {})

    def test_pedido_de_cliente_recibe_foto_salvo_si_esta_oculto(self):
        self.destino['tipos'] = {'cliente': {'clase': 'pedido'}}
        self.ruta.write_text(json.dumps({'id': '1', 'nicho': 'n', 'tipo': 'cliente', 'url': self.URL,
            'encontrado_en': 'publicacion', 'texto': 'Busco taller que confeccione 500 polos en Lima.',
            'capturado': timezone.now().isoformat()}) + '\n', encoding='utf-8')
        self.assertEqual(sincronizar(self.destino, self.ruta)['confirmadas'], 1)
        self.assertEqual(PedidoVisto.objects.get().foto, self.foto)  # nace con ella
        RecepcionBuzon.objects.update(detalle='')
        PedidoVisto.objects.update(oculto=True, foto='')
        self.assertEqual(completar_fotos(self.destino, self.ruta), 0)
        PedidoVisto.objects.update(oculto=False)
        self.assertEqual(completar_fotos(self.destino, self.ruta), 1)
        self.assertEqual(PedidoVisto.objects.get().foto, self.foto)

    def test_la_tarea_pasa_las_claves_del_storage(self):
        ps1 = (Path(__file__).parents[1] / 'scripts' / 'vigilar_actualizacion.ps1').read_text(encoding='utf-8-sig')
        con_nube = ps1.split('function Con-Nube')[1].split('\n}')[0]
        self.assertIn('$env:SUPABASE_URL = ', con_nube)
        self.assertIn('$env:SUPABASE_SERVICE_KEY = ', con_nube)
        self.assertIn('Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY', con_nube)


class DetallesMonitorTests(TestCase):
    def test_carga_detalles_aunque_la_carpeta_del_monitor_no_este_en_sys_path(self):
        import os
        import sys
        from sitio import buzon_consumidor as B

        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / 'datos').mkdir()
            registro = raiz / 'datos' / 'registro_cuentas.json'
            registro.write_text('{}', encoding='utf-8')
            (raiz / 'filtros.py').write_text('valor = 42\n', encoding='utf-8')
            (raiz / 'detalles.py').write_text('from filtros import valor\n', encoding='utf-8')
            try:
                B.detalles_monitor.cache_clear()
                sys.modules.pop('detalles_monitor', None)
                sys.modules.pop('filtros', None)
                con_sys_path = patch.object(sys, 'path', [p for p in sys.path if Path(p or '.').resolve() != raiz])
                with con_sys_path, patch.object(B, 'ruta_registro', return_value=registro):
                    self.assertNotIn(str(raiz), sys.path)
                    self.assertEqual(B.detalles_monitor().valor, 42)
                    self.assertIn(str(raiz), sys.path)
            finally:
                B.detalles_monitor.cache_clear()
                sys.modules.pop('detalles_monitor', None)
                sys.modules.pop('filtros', None)
