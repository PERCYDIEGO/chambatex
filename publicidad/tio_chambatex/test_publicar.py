"""Pruebas de la pestaña Publicar: nunca llaman al monitor ni publican."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import publicar

RED = {'cuenta_nombre': 'ChambaTex', 'semaforo': 'lista', 'motivo': 'Lista', 'cupo_ahora': 2, 'sesion': 'activa', 'hoy': {'hechos': 0, 'tope': 2}, 'bloqueos': []}


class PublicarTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.pesos, self.textos = self.d / 'pesos.json', self.d / 'textos.json'
        self.mp4 = self.d / 'ep02-prueba.mp4'
        self.mp4.touch()
        self.pesos.write_text(json.dumps({'videos': [{'id': 'clientes', 'ruta': 'x.mp4', 'mensaje': 'Hola', 'temas': []}],
                                          'pesos': {'facebook': {'clientes': 1}, 'tiktok': {'clientes': 1}}}), encoding='utf-8')
        self.textos.write_text('{"clientes": "Hola"}', encoding='utf-8')
        ep = {'titulo': 'Prueba', 'descripcion': 'Mira 👉 www.chambatex.pe'}
        for destino, nombre, valor in ((publicar, 'PESOS', self.pesos), (publicar, 'TEXTOS', self.textos), (publicar, '_aprobados', lambda: {2: (self.mp4, ep)})):
            p = patch.object(destino, nombre, valor)
            p.start()
            self.addCleanup(p.stop)
        self.bien = {'video': 'tio_ep2', 'redes': ['tiktok', 'facebook'], 'real': True, 'mensaje': 'A www.chambatex.pe', 'tiktok': 'B www.chambatex.pe'}

    def test_registra_con_peso_cero_y_su_texto(self):
        publicar.registrar(publicar.pedido(self.bien))
        datos = json.loads(self.pesos.read_text(encoding='utf-8'))
        self.assertEqual(datos['videos'][1], {'id': 'tio_ep2', 'mensaje': 'A www.chambatex.pe', 'temas': [], 'ruta': str(self.mp4)})
        self.assertEqual(datos['pesos'], {'facebook': {'clientes': 1, 'tio_ep2': 0}, 'tiktok': {'clientes': 1, 'tio_ep2': 0}})
        self.assertEqual(json.loads(self.textos.read_text(encoding='utf-8'))['ep02-prueba'], 'B www.chambatex.pe')
        self.assertIn(b'\r\n', self.pesos.read_bytes())

    def test_probar_no_cambia_un_texto_ya_registrado(self):
        publicar.registrar(publicar.pedido(self.bien))
        antes = self.pesos.read_bytes(), self.textos.read_bytes()
        publicar.registrar(publicar.pedido({**self.bien, 'real': False, 'mensaje': 'otro', 'tiktok': 'otro'}))
        self.assertEqual((self.pesos.read_bytes(), self.textos.read_bytes()), antes)

    def test_pedidos_malos(self):
        for cambio, campo in (({'video': 'clientes'}, ''), ({'redes': []}, 'redes'), ({'redes': ['instagram']}, 'redes'), ({'real': 'si'}, ''),
                              ({'mensaje': 'sin enlace'}, 'mensaje'), ({'tiktok': 'www.chambatex.pe' * 200}, 'tiktok')):
            with self.subTest(cambio), self.assertRaises(ValueError) as e:
                publicar.pedido({**self.bien, **cambio})
            self.assertEqual(e.exception.campo, campo)
        self.assertEqual(publicar.pedido({**self.bien, 'redes': ['tiktok'], 'mensaje': ''})['redes'], ['tiktok'])

    def test_estado_de_cada_red(self):
        self.assertTrue(publicar._red('facebook', RED)['lista'])
        self.assertFalse(publicar._red('facebook', {**RED, 'semaforo': 'descanso', 'cupo_ahora': 0})['lista'])
        self.assertFalse(publicar._red('facebook', {**RED, 'en_marcha': {'pid': 1}})['lista'])
        subidos = ['Ya se subieron todos los videos; agrega uno nuevo']
        nuevo = {**RED, 'semaforo': 'bloqueada', 'cupo_ahora': 0, 'bloqueos': subidos}
        self.assertTrue(publicar._red('tiktok', nuevo)['lista'])
        self.assertFalse(publicar._red('tiktok', {**nuevo, 'bloqueos': subidos + ['La campaña está pausada en esta red.']})['lista'])
        self.assertFalse(publicar._red('tiktok', {**nuevo, 'sesion': 'pendiente'})['lista'])

    def test_solo_lleva_real_si_se_pidio(self):
        with patch.object(publicar.subprocess, 'run') as run:
            run.return_value.stdout = 'aviso\n' + json.dumps({'resultados': [{'ok': 1, 'plan': ['Grupo A']}]})
            self.assertEqual(publicar.lanzar('tiktok', {'id': 'tio_ep2', 'ruta': 'C:/v.mp4'}, False)['clase'], 'ok')
            orden = run.call_args.args[0]
            self.assertNotIn('--real', orden)
            self.assertNotIn('--dios', orden)
            self.assertEqual(orden[orden.index('--video') + 1], 'C:/v.mp4')
            publicar.lanzar('facebook', {'id': 'tio_ep2', 'ruta': 'C:/v.mp4'}, True)
            self.assertEqual(run.call_args.args[0][-1], '--real')
            self.assertIn('tio_ep2', run.call_args.args[0])
            run.return_value.stdout = ''
            run.return_value.stderr = 'Traceback'
            self.assertIn('pudo haber salido', publicar.lanzar('facebook', {'id': 'a', 'ruta': ''}, True)['texto'])

    def test_resultado_en_palabras(self):
        self.assertEqual(publicar.contar('facebook', {'ok': 1, 'plan': ['A']}, True), {'clase': 'ok', 'texto': 'Publicado en 1 grupo.'})
        self.assertEqual(publicar.contar('facebook', {'ok': 0, 'motivo': 'En descanso.'}, True), {'clase': 'mal', 'texto': 'No se publicó. En descanso.'})
        self.assertEqual(publicar.contar('facebook', {'ok': 1, 'fallos': 1}, True)['clase'], 'mal')
        self.assertEqual(publicar.contar('whatsapp', {'motivo': 'En descanso.'}, False)['clase'], 'aviso')


if __name__ == '__main__':
    unittest.main()
