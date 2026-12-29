"""Pruebas sin red ni navegador: python -m unittest test_tio."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

B = Path(__file__).resolve().parent
sys.path.insert(0, str(B))
import guion
import montaje

CARPETA = B / 'episodios' / 'ep99-prueba'
BASE = {
    'numero': 99, 'tema': 'x', 'titulo': 'Prueba', 'gancho': ['Hola'], 'musica': {'busca': 'El Guapo'}, 'pregunta_final': '¿Y tú?', 'sin_guia': True,
    'tomas': [
        {'id': 'uno', 'escena': 'taller', 'voz': 'rosa', 'texto': '¡Cosió la manga con el cuello!',
         'rosa': {'pose': 'muestra', 'animo': 'renegon', 'objeto': 'polo_manga_cuello'}, 'tio': None},
        {'id': 'mira', 'escena': 'taller', 'voz': None, 'duracion': 1.5, 'rosa': {'pose': 'libre'}, 'tio': None},
        {'id': 'fin', 'escena': 'cierre', 'voz': 'tio', 'texto': guion.ESLOGAN},
    ],
}


def con(**cambios):
    ep = copy.deepcopy(BASE)
    ep['tomas'][0].update(cambios)
    return guion.validar(ep, CARPETA)


class Guion(unittest.TestCase):
    def test_el_guion_base_pasa(self):
        self.assertEqual(guion.validar(BASE, CARPETA), [])

    def test_el_objeto_debe_ser_el_que_dice_la_frase(self):
        errores = con(rosa={'pose': 'muestra', 'objeto': 'polo'})
        self.assertEqual(len(errores), 1)
        self.assertIn('polo_manga_cuello', errores[0])
        self.assertTrue(con(texto='¡Tengo un iPhone!'))
        self.assertEqual(con(texto='¡Tengo un iPhone!', mesa='iphone'), [])

    def test_subtitulos(self):
        self.assertTrue(con(subtitulos=['¡Cosió la manga!']))
        self.assertEqual(con(subtitulos=['¡Cosió la manga', 'con el cuello!']), [])
        texto = 'Ya, ya, ya... no me reniegues, pues. Ahorita saco mi arma secreta, sobri.'
        partes = guion.partir_subtitulos(texto)
        self.assertEqual(' '.join(partes), texto)
        self.assertLessEqual(max(map(len, partes)), guion.ANCHO_SUBTITULO)

    def test_rechaza_lo_que_no_se_puede_producir(self):
        self.assertTrue(con(archivo='../../../../../secreto.wav'))
        self.assertTrue(con(archivo='voces/no_existe.wav'))
        self.assertTrue(con(voz='tio'))
        self.assertTrue(con(plano='dron'))
        self.assertTrue(con(texto='¡Cientos de pedidos!'))
        self.assertTrue(guion.validar({**BASE, 'tomas': BASE['tomas'][:-1]}, CARPETA))

    def test_datos_basura_no_revientan(self):
        for basura in (None, [], {}, {'tomas': [None, 3, {'id': [], 'escena': {}, 'tio': 5, 'mesa': []}]}, {'tomas': 'x', 'musica': []}):
            self.assertTrue(guion.validar(basura, CARPETA))

    def test_la_guia_es_obligatoria_y_se_completa_sola(self):
        ep = copy.deepcopy(BASE)
        del ep['sin_guia']
        self.assertIn('guía', ' '.join(guion.validar(ep, CARPETA)))
        for publico in guion.GUIAS:
            ep['tomas'][1] = {'id': 'guia', 'escena': 'celular', 'celular': {'guia': publico, 'datos': {'prenda': 'Buzos', 'mensaje': 'no'}}}
            self.assertEqual(guion.validar(ep, CARPETA), [])
            toma = guion.completar(ep)['tomas'][1]
            self.assertIn('www.chambatex.pe', toma['texto'])
            self.assertEqual(toma['celular']['pasos'][-1]['pantalla'], 'chat')
            self.assertNotIn('{', toma['celular']['datos']['mensaje'])
            self.assertNotEqual(toma['celular']['datos']['mensaje'], 'no')
        self.assertNotIn('texto', ep['tomas'][1])  # el guion guardado queda corto
        ep['tomas'][1]['celular'] = {'guia': 'nadie'}
        self.assertTrue(guion.validar(ep, CARPETA))

    def test_lugares_y_personajes(self):
        dos = {'voz': 'cliente', 'lugar': 'cliente', 'cliente': {'pose': 'cadera', 'objeto': 'polo_manga_cuello'}}
        self.assertEqual(con(**dos), [])
        self.assertTrue(con(**dos, tio={'pose': 'libre'}))  # con Rosa ya son tres
        self.assertTrue(con(lugar='gamarra', maquina='recta'))
        self.assertTrue(con(lugar='luna'))
        elegido = {'lugares': ['gamarra'], 'personajes': ['rosa']}
        self.assertEqual(len(guion._cumple(BASE, elegido)), 1)

    def test_la_camara_no_deja_fuera_a_quien_habla(self):
        for plano, queda in (('objeto_cliente', 'general'), ('objeto_rosa', 'objeto_rosa'), ('general', 'general')):
            toma = {'voz': 'rosa', 'plano': plano}
            guion._enfocar_a_quien_habla(toma)
            self.assertEqual(toma['plano'], queda)

    def test_un_iphone_tambien_es_un_celular(self):
        ep = copy.deepcopy(BASE)
        ep['tomas'][0].update(texto='Se buscan desde el celular.', rosa={'pose': 'muestra', 'objeto': 'iphone'})
        self.assertEqual(guion.validar(ep, Path('.')), [])

    def test_panel_arma_ordenes_seguras(self):
        import panel
        args = panel.orden({'accion': 'nuevo', 'tema': '--sin pedidos', 'prompt': '-x\ny', 'lugares': ['gamarra', 'cliente'], 'publico': 'clientes'})
        self.assertEqual(args[-2:], ['--', '--sin pedidos'])
        self.assertIn('--lugares=gamarra,cliente', args)
        self.assertIn('--prompt=-x y', args)
        for malo in ({'accion': 'borrar'}, {'accion': 'nuevo', 'tema': ''}, {'accion': 'video', 'episodio': '../x'}):
            with self.assertRaises(ValueError):
                panel.orden(malo)

    def test_musica_por_tema(self):
        self.assertEqual(guion.elegir_musica(['presumido']), 'El Guapo')
        self.assertEqual(guion.elegir_musica(['nada']), 'Sonido Amazonico')


class Montaje(unittest.TestCase):
    def test_tiempos_seguidos_y_mezcla_completa(self):
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)
            (carpeta / 'voces').mkdir()
            for id in ('uno', 'fin'):
                with wave.open(str(carpeta / 'voces' / f'{id}.wav'), 'wb') as w:
                    w.setparams((1, 2, 24000, 0, 'NONE', ''))
                    w.writeframes((np.sin(np.arange(36000) / 9) * 9000).astype('<i2').tobytes())
            with mock.patch.object(montaje, 'leer_musica', lambda m, d: np.full((round(d * 48000), 2), .1)):
                datos = montaje.preparar(BASE, carpeta)
            tomas = datos['tomas']
            self.assertEqual(tomas[0]['inicio'], 0)
            for a, b in zip(tomas, tomas[1:]):
                self.assertEqual(a['fin'], b['inicio'])
            self.assertAlmostEqual(tomas[1]['fin'] - tomas[1]['inicio'], 1.5, delta=.04)
            self.assertGreaterEqual(tomas[2]['fin'], tomas[2]['voz_fin'] + 2.2)
            with wave.open(str(carpeta / 'salida' / 'mezcla.wav')) as w:
                self.assertAlmostEqual(w.getnframes() / 48000, datos['fin'], places=3)
            texto = (carpeta / 'salida' / 'tiempos.js').read_text(encoding='utf-8')
            self.assertEqual(json.loads(texto.removeprefix('const MONTAJE = ').strip().rstrip(';'))['fin'], datos['fin'])

    def test_ensayo_de_la_guia_sin_gastar_voces(self):
        ep = copy.deepcopy(BASE)
        ep['tomas'][1] = {'id': 'guia', 'escena': 'celular', 'celular': {'guia': 'clientes'}}
        with tempfile.TemporaryDirectory() as temporal, mock.patch('voces.GUIAS_VOZ', Path(temporal) / 'guias'):
            guia = montaje.preparar(guion.completar(ep), Path(temporal), ensayo=True)['tomas'][1]
        inicios = [p['inicio'] for p in guia['pasos']]
        self.assertEqual(inicios, sorted(inicios))
        dichos = [p['dice'] for p in guia['pasos']]
        self.assertTrue(all(any(s['texto'] in d for d in dichos) for s in guia['subtitulos']))
        self.assertGreaterEqual(inicios[0], guia['inicio'])
        self.assertGreaterEqual(guia['fin'] - inicios[-1], 4)


if __name__ == '__main__':
    unittest.main()
