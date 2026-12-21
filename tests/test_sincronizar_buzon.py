import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from avisos.models import Aviso, PedidoVisto
from sitio.models import RecepcionBuzon
from sitio.buzon_consumidor import sincronizar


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
