"""Pruebas sin red ni navegador: python -m unittest test_tio."""

import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock
import wave

import numpy as np

B = Path(__file__).resolve().parent
sys.path.insert(0, str(B))
import guion
import montaje
import video
import voces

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
        self.assertEqual(guion.partir_subtitulos('Malograste cien polos y viene el auditor.'), ['Malograste cien polos', 'y viene el auditor.'])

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

    def test_prendas_malogradas(self):
        for q in guion.MALOGRADAS:
            self.assertIn(guion.CATALOGO['objetos'][q]['palabras'][0], [guion.CATALOGO['objetos'][b]['palabras'][0] for b in ('polo', 'pantalon')])
        manchado = {'pose': 'muestra', 'objeto': 'polo_manchado'}
        self.assertEqual(con(texto='¡El polo está manchado!', rosa=manchado), [])
        self.assertTrue(con(texto='¡El polo está manchado!', rosa={'pose': 'muestra', 'objeto': 'polo_hueco'}))
        ep = {**copy.deepcopy(BASE), 'color_prenda': 'fucsia'}
        self.assertIn('fucsia', guion.validar(ep, CARPETA)[0])

    def test_dialogos_sanos_no_piden_prenda_malograda(self):
        sanos = ('Rosa, cose la manga y después el cuello del polo.', '¡Una manga larga por polo, son cien!', '¡Cose una manga y corta la otra!',
                 '¡Basta! Me quedé torcido de tanto coser.', '¡Ya no me entra la cabeza de tanto pedido!')
        for texto in sanos:
            self.assertEqual(con(texto=texto, rosa={'pose': 'muestra', 'objeto': 'polo'}), [], texto)
        self.assertEqual(con(texto='¡El pantalón está descosido!', rosa={'pose': 'muestra', 'objeto': 'pantalon_disparejo'}), [])
        for texto, falla in (('La manga del polo sale del cuello.', 'polo_manga_cuello'), ('¡El polo está descosido!', 'polo_descosido'),
                             ('Una manga quedó más larga.', 'polo_mangas_disparejas'), ('El cuello salió chiquito.', 'polo_cuello_chico'),
                             ('¡La basta quedó chueca!', 'polo_chueco'), ('¡El polo tiene un hueco!', 'polo_hueco'),
                             ('¡Manchaste el polo!', 'polo_manchado'), ('Una pierna quedó más corta.', 'pantalon_disparejo')):
            self.assertIn(falla, ' '.join(con(texto=texto, rosa={'pose': 'muestra', 'objeto': 'tijera'})), texto)

    def test_no_repite_la_falla_de_los_ultimos_episodios(self):
        with tempfile.TemporaryDirectory() as d:
            for n, falla in ((1, 'polo_hueco'), (2, 'polo_descosido'), (3, 'polo_manchado'), (4, 'polo'), (5, 'polo_chueco')):
                (Path(d) / f'ep{n:02d}-x').mkdir()
                (Path(d) / f'ep{n:02d}-x' / 'episodio.json').write_text(json.dumps({'objeto': falla}), encoding='utf-8')
            nuevo = Path(d) / 'ep05-x'
            self.assertEqual(guion._fallas_recientes(nuevo, 'mañana te pago'), ['polo_descosido', 'polo_manchado'])
            self.assertEqual(guion._fallas_recientes(nuevo, 'el polo manchado'), ['polo_descosido'])

    def test_consideraciones(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(guion, 'CONSIDERACIONES', Path(d) / 'c.txt'):
            self.assertEqual(guion.consideraciones(), '')
            guion.guardar_consideraciones('  Siempre Gamarra.\r\nSin «causa». ')
            self.assertEqual(guion.consideraciones(), 'Siempre Gamarra.\nSin «causa».')
            guion.CONSIDERACIONES.write_bytes('mañana'.encode('cp1252'))
            self.assertEqual(guion.consideraciones(), 'mañana')
            guion.guardar_consideraciones('Siempre Gamarra.')
            with self.assertRaises(ValueError):
                guion.guardar_consideraciones('x' * (guion.MAX_CONSIDERACIONES + 1))
            with mock.patch.object(guion, 'pedir_texto', side_effect=OSError) as pedir, self.assertRaises(OSError):
                guion.crear('x', 1, Path(d) / 'ep01-x')
            self.assertIn('Siempre Gamarra.', pedir.call_args[0][0])

    def test_cada_escena_dice_su_parte_viral(self):
        import panel
        tomas = [{'escena': x} for x in ['taller'] * 5 + ['celular', 'celular', 'taller', 'cierre', 'cierre']]
        self.assertEqual(panel._partes(tomas), ['gancho', 'lio', 'empeora', 'empeora', 'giro', 'guia', 'guia', 'remate', 'cierre', 'cierre'])

    def test_prompt_que_se_ve_es_el_que_se_manda(self):
        elegido = {'publico': 'clientes', 'lugares': ['gamarra', 'taller'], 'personajes': ['tio', 'rosa'], 'humor': 'renegon', 'estilo': 'lista', 'equipo': 'pc', 'largo': 'larga', 'musica': 'Muraya', 'prompt': 'Rosa se ríe.'}
        import panel
        import tio
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tio, 'EPISODIOS', Path(d)):
            for ajuste in ('', '- HUMOR: seco y corto.\n- Que llueva.'):
                visto = panel.ver_prompt({'tema': 'un tema', **elegido, 'ajuste': ajuste, 'pasos': guion.pasos(), 'consideraciones': guion.consideraciones()})
                with mock.patch.object(guion, 'pedir_texto', side_effect=OSError) as pedir, self.assertRaises(OSError):
                    guion.crear('un tema', tio.siguiente(), Path(d) / 'ep-un-tema', '', {**elegido, 'ajuste': ajuste})
                self.assertEqual(visto['completo'], pedir.call_args[0][0])
                self.assertIn(ajuste or visto['pedido'], visto['completo'])
            for dato in ('gamarra, taller', 'tio, rosa', 'Muraya', 'Rosa se ríe.', 'GUÍA:', 'DURACIÓN:', 'HUMOR'):
                self.assertIn(dato, visto['pedido'])
            self.assertNotIn('Muraya» (', visto['completo'].split('PERSONAJES\n')[0])
            self.assertIn('otra: x', guion._pedido({'publico': 'clientes', 'ajuste': ajuste, 'evita': ['otra: x']}))
            with self.assertRaises(ValueError):
                panel.ver_prompt({'tema': 'x', 'humor': 'no-existe'})
        args = panel.orden({'accion': 'nuevo', 'modo': 'prueba', 'tema': 'un tema', 'ajuste': ajuste})
        self.assertIn('--ajuste=' + ajuste, args)

    def test_todos_agarran_todo(self):
        """La mano cae justo en el punto de agarre: cada personaje × objeto × lado × altura."""
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            navegador = p.chromium.launch(headless=True)
            pagina = navegador.new_page()
            pagina.goto((guion.B / 'motor' / 'catalogo.html').as_uri())
            r = pagina.evaluate("""() => { const malas = []; let manos = 0;
              for (const q of ['tio', ...Object.keys(TRAJES)]) for (const n in OBJETOS) for (const lado of [-1, 1]) for (const alto of [false, true]) {
                const s = q === 'tio' ? .81 : .83, e = tamano(n, alto) / s, g = sostener(n, lado, alto, e);
                enMano(n, g, lado, e, 0).manos.forEach((h, i) => { manos++;
                  const m = g.dos ? (i ? 1 : -1) : -lado, b = brazoHasta(m * (q === 'tio' ? 92 : 84), -548, m, 14, 6, {...h, peso: 1});
                  if (Math.hypot(b.hx - h.x, b.hy - h.y) > 3) malas.push([q, n, lado, alto]);
                  if (b.ey < -548 || m * b.ex < 84) malas.push([q, n, lado, alto, 'codo en la cara']); });
                if (!/M-13 8V30|M10-24Q/.test(personaCon(q, n, lado, alto, 0, 0))) malas.push([q, n, 'mano abierta']); }
              return {malas, manos, objetos: Object.keys(OBJETOS), colores: Object.keys(COLORES)}; }""")
            navegador.close()
        self.assertEqual(r['malas'], [])
        self.assertGreater(r['manos'], 2000)
        self.assertEqual(set(r['objetos']), set(guion.CATALOGO['objetos']))
        self.assertEqual(r['colores'], guion.CATALOGO['colores_prenda'])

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

    def test_cada_personaje_tiene_ficha_dibujo_y_dos_voces(self):
        trajes = (B / 'motor' / 'personajes.js').read_text(encoding='utf-8').split('const TRAJES={')[1]
        for q in guion.QUIENES:
            self.assertEqual(set(guion.FICHAS[q]), {*guion.LARGOS, 'edad'}, q)
            self.assertTrue(q in voces.VOCES and q in voces.VOCES_PRUEBA, q)
            self.assertTrue(q == 'tio' or f'{q}:{{piel' in trajes, q)
        self.assertEqual(sorted(sum(guion.CATALOGO['grupos'].values(), [])), sorted(guion.QUIENES), 'cada uno va en un solo grupo')
        self.assertEqual(list(guion.CATALOGO['oficios_grupo']), list(guion.CATALOGO['grupos']))
        for lista in (voces.VOCES, voces.VOCES_PRUEBA):
            self.assertEqual(set(lista), set(guion.QUIENES))
            self.assertEqual(len({v[0] if isinstance(v, tuple) else v for v in lista.values()}), len(lista), 'dos personajes suenan igual')
        mujeres = {voces.VOCES['rosa'][0], 'Kore', 'Aoede', 'Leda', 'Zephyr', 'Autonoe', 'Callirrhoe', 'Despina', 'Erinome', 'Laomedeia', 'Achernar', 'Gacrux', 'Pulcherrima', 'Vindemiatrix', 'Sulafat'}
        for q, (voz, como) in voces.VOCES.items():
            self.assertEqual(voz in mujeres, 'mujer' in como.lower(), f'{q}: la voz no es de su género')

    def test_la_ficha_se_edita_y_vuelve_al_original(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(guion, 'CAMBIOS', Path(d) / 'p.json'):
            for q, original in guion.FICHAS.items():
                guion.guardar_personaje(q, {**original, 'habla': 'Habla bajito y dice «ya pues».'})
                self.assertEqual(guion.personajes()[q], {**original, 'habla': 'Habla bajito y dice «ya pues».'})
            guion.guardar_personaje('tio', guion.FICHAS['tio'])
            self.assertEqual(guion.personajes()['tio'], guion.FICHAS['tio'])
            self.assertNotIn('tio', json.loads(guion.CAMBIOS.read_text(encoding='utf-8')))
            antes = guion.CAMBIOS.read_bytes()
            rosa = guion.FICHAS['rosa']
            for campo, valor in (('nombre', ' '), ('nombre', 'junior'), ('edad', '17'), ('edad', 'x'), ('personalidad', 'a' * 401), ('habla', None)):
                with self.assertRaises(guion.FichaMala) as e:
                    guion.guardar_personaje('rosa', {**rosa, campo: valor})
                self.assertEqual(e.exception.campo, campo)
            with self.assertRaises(ValueError):
                guion.guardar_personaje('nadie', rosa)
            self.assertEqual(guion.CAMBIOS.read_bytes(), antes)

    def test_personajes_danado_se_aparta_y_el_panel_sigue(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(guion, 'CAMBIOS', Path(d) / 'p.json'):
            for malo in ('', '{"tio":', '[]', '{"tio":null}', '{"tio":{"nota":"x","edad":"a"}}'):
                guion.CAMBIOS.write_text(malo, encoding='utf-8')
                self.assertEqual(guion.personajes(), guion.FICHAS)
                guion.guardar_personaje('tio', {**guion.FICHAS['tio'], 'edad': 60})
                self.assertEqual(guion.personajes()['tio']['edad'], 60)
            self.assertEqual((Path(d) / 'p.danado.json').read_text(encoding='utf-8'), '[]')

    def test_un_iphone_tambien_es_un_celular(self):
        ep = copy.deepcopy(BASE)
        ep['tomas'][0].update(texto='Se buscan desde el celular.', rosa={'pose': 'muestra', 'objeto': 'iphone'})
        self.assertEqual(guion.validar(ep, Path('.')), [])

    def test_panel_arma_ordenes_seguras(self):
        import panel
        args = panel.orden({'accion': 'nuevo', 'modo': 'prueba', 'tema': '--sin pedidos', 'prompt': '-x\ny', 'lugares': ['gamarra', 'cliente'], 'publico': 'clientes'})
        self.assertEqual(args[-2:], ['--', '--sin pedidos'])
        self.assertIn('--lugares=gamarra,cliente', args)
        self.assertIn('--prompt=-x y', args)
        self.assertIn('--modo=prueba', args)
        for malo in ({'accion': 'borrar'}, {'accion': 'nuevo', 'modo': 'real', 'tema': ''}, {'accion': 'nuevo', 'tema': 'sin modo'}, {'accion': 'video', 'episodio': '../x'}):
            with self.assertRaises(ValueError):
                panel.orden(malo)

        self.assertIn('--musica=El Guapo', panel.orden({'accion': 'nuevo', 'modo': 'real', 'tema': 'un tema', 'musica': 'El Guapo'}))
        for vieja in ('voces', 'video'):
            with self.assertRaises(ValueError):
                panel.orden({'accion': vieja, 'episodio': 'ep03'})

    def bueno(self):
        """Un guion completo que cumple todo lo que se exige para compartirse."""
        ep = copy.deepcopy(BASE)
        textos = ['Tío, el cliente del polo está en la puerta.', 'Dile que salí a buscar maquinista por toda la galería.',
                  'Ya te vio escondido detrás de la remalladora, tío.', 'Entonces dile que soy un maniquí muy bien hecho.',
                  'Los maniquíes no sudan ni piden otro cafecito, tío.']
        tomas = [{'id': f't{i}', 'escena': 'taller', 'voz': 'rosa', 'texto': x, 'rosa': {'pose': 'libre'}} for i, x in enumerate(textos)]
        ep.update(tomas=[*tomas[:4], {'id': 'guia', 'escena': 'celular', 'celular': {'guia': 'clientes'}}, tomas[4],
                         {'id': 'puente', 'escena': 'cierre', 'voz': 'tio', 'texto': '¿Se te fue el maquinista? Publica tu aviso en ChambaTex.'}, BASE['tomas'][-1]],
                  tema='el que se esconde del cliente', viral={'frase': 'soy un maniquí muy bien hecho', 'giro': 't3', 'por_que': 'Todos se escondieron alguna vez.'},
                  historia={'quiere': 'a', 'falla_por': 'b', 'por_eso': 'c', 'la_guia_resuelve': 'd'},
                  pregunta_final='¿Quién se esconde más: el jefe o el maquinista?', descripcion='Nos pasó. www.chambatex.pe #textil #gamarra #taller')
        return ep

    def test_lo_viral_se_exige_al_escribir(self):
        self.assertEqual(guion._engancha(self.bueno()), [])

        def mal(cambio):
            ep = self.bueno()
            cambio(ep)
            return ' '.join(guion._engancha(ep))
        for esperado, cambio in {
            '12 palabras': lambda e: e['tomas'][0].update(texto='uno ' * 13),
            'viral.giro': lambda e: e['viral'].update(giro='t1'),
            'viral.frase': lambda e: e['viral'].update(frase='algo que nadie dijo'),
            'repite el tema': lambda e: e.update(tema='soy un maniquí muy bien hecho'),
            'de 40 a 65': lambda e: e['tomas'][1].update(texto='Sí.'),
            'al menos 4': lambda e: e['tomas'].pop(0),
            'historia': lambda e: e.pop('historia'),
            'Rosa no está': lambda e: e['tomas'][1].update(texto='Sobrina, dile que salí a buscar maquinista por toda la galería.', rosa=None),
            'se ve sana': lambda e: e['tomas'][2].update(texto='Ya te vio y dice que el polo está malogrado, tío.'),
            'una sola prenda': lambda e: e['tomas'][2].update(texto='Ya te vio escondido detrás de ese pantalón, tío.'),
            'Falta el puente': lambda e: e['tomas'].pop(-2),
            'no tiene que ver': lambda e: e['tomas'][-2].update(texto='Entra a ChambaTex, regístrate y mira todo lo bonito.'),
            'no puede asegurar': lambda e: e['tomas'][-2].update(texto='¿Sin maquinista? En ChambaTex te escriben.'),
            'sí o no': lambda e: e.update(pregunta_final='¿Tienes un tío que se esconde?'),
        }.items():
            with self.subTest(esperado):
                self.assertIn(esperado, mal(cambio))

    def test_el_puente_va_solo_antes_del_cierre(self):
        self.assertNotIn('puente', ' '.join(guion.validar(self.bueno(), CARPETA)))
        for cambio in ({'texto': 'Busca maquinista en la web y te escriben hoy.'}, {'voz': 'rosa'}, {'texto': 'ChambaTex y ya.'}, {'texto': 'ChambaTex ' * 11}):
            ep = self.bueno()
            ep['tomas'][-2].update(cambio)
            self.assertIn('El puente', ' '.join(guion.validar(ep, CARPETA)))
        ep = self.bueno()
        ep['tomas'].insert(0, ep['tomas'].pop(-2))
        self.assertIn('Solo el puente', ' '.join(guion.validar(ep, CARPETA)))

    def test_los_pasos_se_editan_y_llegan_a_la_ia(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(guion, 'CAMBIOS_PASOS', Path(d) / 'pasos_viral.json'):
            original = guion.pasos()
            guion.guardar_pasos({**original, 'remate': 'El Tío siempre termina durmiendo en la mesa.'})
            self.assertEqual(json.loads(guion.CAMBIOS_PASOS.read_text(encoding='utf-8')), {'remate': 'El Tío siempre termina durmiendo en la mesa.'})
            with mock.patch.object(guion, 'pedir_texto', side_effect=OSError) as g:
                self.assertRaises(OSError, guion.crear, 'tema', 4, Path(d) / 'ep04-b')
                guion.criticar(self.bueno())
            for pedido in g.call_args_list:
                self.assertIn('termina durmiendo en la mesa', pedido.args[0])
            for malo in ('corto', 'x' * 501):
                with self.assertRaises(guion.FichaMala) as mal:
                    guion.guardar_pasos({'giro': malo})
                self.assertEqual(mal.exception.campo, 'giro')
            guion.guardar_pasos({'remate': ''})
            self.assertEqual(guion.pasos(), original)
            guion.CAMBIOS_PASOS.write_text('{roto', encoding='utf-8')
            self.assertEqual(guion.pasos(), original)
            self.assertTrue((Path(d) / 'pasos_viral.danado.json').exists())

    def test_persona_o_maquina_se_entiende_y_cuadra_con_la_guia(self):
        def dice(texto, guia='personal', **cambios):
            ep = {**self.bueno(), **cambios}
            ep['tomas'][0]['texto'] = texto
            ep['tomas'][4]['celular']['guia'] = guia
            return ' '.join(guion._logica(ep))
        for texto in ('¡Se me fue la remalladora, pe!', 'La remalladora se me fue.', 'Necesito una recta para hoy.'):
            self.assertIn('persona o la máquina', dice(texto))
        self.assertIn('se malogra una máquina', dice('¡Se malogró la máquina remalladora!'))
        self.assertIn('La publicación', dice('Hola.', descripcion='300 polos… ¡y se murió la remalladora! #gamarra'))
        for texto in ('¡Se me fue mi maquinista!', 'Falta un maquinista de remalladora.', 'Ya te vio detrás de la remalladora. Se fue.',
                      '¡Arruinaste el polo! ¡Necesitamos maquinista ya!'):
            self.assertEqual(dice(texto, descripcion='Falta personal. #remalladora'), '')
        self.assertEqual(dice('Busco una máquina recta.', 'taller'), '')

    def test_el_editor_avisa_pero_no_bloquea(self):
        with mock.patch.object(guion, 'validar', return_value=[]), mock.patch.object(guion, '_cumple', return_value=[]), \
                mock.patch.object(guion, 'pedir_texto', side_effect=lambda p, **_: json.dumps({'fallas': ['Remate flojo.']} if 'editor exigente' in p else self.bueno())):
            ep, errores = guion.crear('x', 99, CARPETA)
        self.assertEqual((ep['avisos'], errores), (['Remate flojo.'], []))
        with mock.patch.object(guion, 'pedir_texto', side_effect=OSError):
            self.assertEqual(guion.criticar(self.bueno()), [])

    def test_guia_en_computadora_y_video_mas_largo(self):
        import panel
        args = panel.orden({'accion': 'nuevo', 'modo': 'prueba', 'tema': 'un tema', 'equipo': 'pc', 'largo': 'larga'})
        self.assertLessEqual({'--equipo=pc', '--largo=larga'}, set(args))
        corta, larga = (json.loads(guion._plantilla({'publico': 'chamba', 'largo': k})) for k in ('corta', 'larga'))
        self.assertEqual(len(larga) - len(corta), 2)
        ep = self.bueno()
        self.assertEqual(guion._engancha(ep), [])
        self.assertIn('deben ser de 65 a 110', ' '.join(guion._engancha({**ep, 'largo': 'larga'})))
        guia = next(t for t in ep['tomas'] if t['escena'] == 'celular')['celular']
        guia['equipo'] = 'pc'
        self.assertFalse([e for e in guion.validar(ep, Path('.')) if 'dispositivo' in e])
        guia['equipo'] = 'tablet'
        self.assertTrue([e for e in guion.validar(ep, Path('.')) if 'dispositivo' in e])

    def test_la_guia_solo_usa_filtros_que_la_web_tiene(self):
        ep = self.bueno()
        guia = next(t for t in ep['tomas'] if t['escena'] == 'celular')['celular']
        guia['datos'] = {'prenda': 'Capas de superhéroe'}
        self.assertIn('Capas de superhéroe', ' '.join(guion._engancha(ep)))
        web = (guion.B / 'motor' / 'web.js').read_text(encoding='utf-8')
        for equipo in guion.CATALOGO['guias_equipo']:
            self.assertIn(f'"{equipo}/', web)

    def test_un_guion_roto_no_borra_la_lista_del_panel(self):
        import panel
        with tempfile.TemporaryDirectory() as d:
            for nombre, texto in (('ep98-roto', '{'), ('ep99-bueno', json.dumps(BASE))):
                (Path(d) / nombre).mkdir()
                (Path(d) / nombre / 'episodio.json').write_text(texto, encoding='utf-8')
            with mock.patch.object(panel.tio, 'EPISODIOS', Path(d)):
                bueno, roto = panel.episodios()
        self.assertEqual(set(bueno), set(roto))  # la página lee los mismos campos en los dos
        self.assertTrue(roto['errores'])

    def test_la_cancion_elegida_manda(self):
        with mock.patch.object(guion, 'pedir_texto', return_value=json.dumps(BASE)) as pedido:
            ep, _ = guion.crear('x', 99, CARPETA, opciones={'musica': 'Muraya'})
        self.assertEqual(ep['musica']['busca'], 'Muraya')
        self.assertIn('Muraya» (Hechicera', pedido.call_args_list[0].args[0])

    def test_otro_guion_conserva_el_anterior(self):
        import tio
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d)
            (carpeta / 'episodio.json').write_text(json.dumps(BASE), encoding='utf-8')
            nuevo = {**BASE, 'titulo': 'Otra'}
            with mock.patch.object(guion, 'crear', return_value=(dict(nuevo), ['mal'])), self.assertRaises(SystemExit):
                tio.otro(carpeta)
            leer = lambda n: json.loads((carpeta / n).read_text(encoding='utf-8'))
            self.assertEqual(leer('episodio.json')['titulo'], 'Prueba')
            with mock.patch.object(guion, 'crear', return_value=(dict(nuevo), [])) as crear:
                tio.otro(carpeta)
            self.assertEqual(crear.call_args.args[4]['evita'], ['Prueba: Hola'])
            with mock.patch.object(guion, 'crear', return_value=({**BASE, 'titulo': 'Tercera'}, [])):
                tio.otro(carpeta)
            vistos = [leer('episodio.json')['titulo']]
            for _ in range(3):
                tio.volver(carpeta)
                vistos.append(leer('episodio.json')['titulo'])
            self.assertEqual(vistos, ['Tercera', 'Otra', 'Prueba', 'Tercera'])  # da la vuelta y no se pierde ninguna

    def test_crear_con_un_episodio_en_revision_guarda_otra_version(self):
        import contextlib, tio
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tio, 'EPISODIOS', Path(d)), contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(guion, 'crear', side_effect=lambda *a: ({**BASE, 'titulo': a[0]}, [])) as crear:
                self.assertIsNone(tio.en_revision())
                carpeta = tio.nuevo('primer tema', None, False, {'publico': 'clientes'})
                self.assertEqual(tio.nuevo('segundo tema', None, False, {'publico': 'chamba'}), carpeta)
            titulo = lambda n: json.loads((carpeta / n).read_text(encoding='utf-8'))['titulo']
            self.assertEqual((titulo('episodio.json'), titulo('anterior-500.json')), ('segundo tema', 'primer tema'))
            with mock.patch.object(guion, 'crear', return_value=(dict(BASE), ['mal'])), self.assertRaises(SystemExit):
                tio.nuevo('tercer tema', None, False)
            self.assertEqual(titulo('episodio.json'), 'segundo tema')  # si sale mal, no se pierde
            (carpeta / 'salida').mkdir()
            (carpeta / 'salida' / f'{carpeta.name}.mp4').write_bytes(b'x')
            with self.assertRaises(tio.ErrorDeSerie):
                tio.nuevo('cuarto tema', None, False)

    def test_sobri_y_frase_para_repetir(self):
        toma = {'id': 'uno', 'escena': 'taller', 'voz': 'tio', 'texto': '¡Corre, sobri! Gritar no trae maquinistas al taller, pues.', 'tio': {'pose': 'cadera'}, 'encargado': {'pose': 'cadera'}}
        ep = {'tomas': [toma], 'viral': {'frase': 'Gritar como loco no trae ningún maquinista nuevo hasta el taller de costura'}}
        guion._acortar_frase(ep)
        self.assertEqual(ep['viral']['frase'], 'Gritar no trae maquinistas al taller, pues')
        hay = lambda: [e for e in guion._engancha(ep) if 'sobri' in e or 'viral.frase' in e]
        self.assertEqual(hay(), [])
        toma['encargado'] = None
        self.assertEqual(len(hay()), 1)
        toma.update(texto='¡Corre, sobrina!', encargado={'pose': 'cadera'})
        self.assertIn('Rosa no está', ' '.join(guion._engancha(ep)))

    def test_sin_cupo_pasa_a_otro_modelo(self):
        sin_cupo = guion.urllib.error.HTTPError('', 429, '', {}, None)
        listo = {'candidates': [{'content': {'parts': [{'text': 'hola'}]}}]}
        with mock.patch.object(guion, 'gemini', side_effect=[sin_cupo, listo]) as g:
            self.assertEqual(guion.pedir_texto('x'), 'hola')
        self.assertIn(guion.MODELOS[1], g.call_args.args[0])
        with mock.patch.object(guion, 'gemini', side_effect=sin_cupo) as g, mock.patch.object(guion, 'respaldo', return_value='') as r:
            self.assertRaises(OSError, guion.pedir_texto, 'x')
            self.assertEqual(g.call_count, len(guion.MODELOS))
            r.return_value = 'local'
            self.assertEqual(guion.pedir_texto('x'), 'local')
            self.assertRaises(OSError, guion.pedir_texto, 'x', tools=[])
        saturado = urllib.error.HTTPError('u', 503, '', {}, None)
        with mock.patch.object(guion, '_colgados', set()), mock.patch.object(guion.time, 'sleep'), \
                mock.patch.object(guion, 'gemini', side_effect=[TimeoutError(), saturado, saturado, listo, listo]) as g:
            self.assertEqual(guion.pedir_texto('x'), 'hola')
            self.assertEqual(guion.pedir_texto('x'), 'hola')
        pedidos = [c.args[0].split('/')[1].split(':')[0] for c in g.call_args_list]
        self.assertEqual(pedidos, [*guion.MODELOS, *guion.MODELOS[1:2] * 2])  # el colgado no se vuelve a esperar

    def test_prueba_no_toca_gemini_y_real_no_cae_en_la_local(self):
        import tio
        with mock.patch.object(guion, 'gemini', side_effect=OSError) as g, mock.patch.object(guion, 'respaldo', return_value='local') as r, \
                mock.patch.object(guion, '_colgados', set()):
            with mock.patch.object(guion, 'MODO', 'prueba'):
                self.assertEqual(guion.pedir_texto('x'), 'local')
                g.assert_not_called()
                r.return_value = ''
                self.assertRaises(OSError, guion.pedir_texto, 'x')
                self.assertIn('Hermes', tio._motivo(OSError()))
            r.reset_mock(return_value=False)
            with mock.patch.object(guion, 'MODO', 'real'):
                self.assertRaises(OSError, guion.pedir_texto, 'x')
            r.assert_not_called()

    def test_codex_escribe_solo_en_su_modo(self):
        import panel
        import tio
        def responde(orden, **_):
            Path(orden[orden.index('-o') + 1]).write_text('```json\n{"a": 1}\n```', encoding='utf-8')
            self.assertEqual(orden[orden.index('--sandbox') + 1], 'read-only')
            return mock.Mock(returncode=0, communicate=lambda *_, **__: (b'', None))
        with mock.patch.object(guion, 'MODO', 'codex'), mock.patch.object(guion.shutil, 'which', return_value='codex'), \
                mock.patch.object(guion, 'gemini') as g, mock.patch.object(guion, 'respaldo') as r:
            with mock.patch.object(guion.subprocess, 'Popen', side_effect=responde):
                self.assertEqual(guion.pedir_texto('x'), '{"a": 1}')
            with mock.patch.object(guion.subprocess, 'Popen', return_value=mock.Mock(returncode=1, communicate=lambda *_, **__: (b'ERROR: Your workspace is out of credits.', None))), \
                    self.assertRaises(OSError) as fallo:
                guion.pedir_texto('x')
            self.assertIn('sin cupo', tio._motivo(fallo.exception))
            self.assertIn('Codex', tio._motivo(OSError()))
            g.assert_not_called()
            r.assert_not_called()
        self.assertIn('--modo=codex', panel.orden({'accion': 'nuevo', 'modo': 'codex', 'tema': 'un tema'}))
        self.assertRaises(ValueError, panel._modo, {'modo': 'codex'})  # el video es de prueba o real

    def test_respaldo_local_prueba_otro_modelo_y_limpia_el_json(self):
        hermes = mock.MagicMock()
        hermes.__enter__.return_value.read.return_value = json.dumps({'choices': [{'message': {'content': '```json\n{"a": 1}\n```'}}]}).encode()
        with mock.patch.object(guion.urllib.request, 'urlopen', side_effect=[OSError, hermes]):
            self.assertEqual(guion.respaldo('x'), '{"a": 1}')
        with mock.patch.object(guion.urllib.request, 'urlopen', side_effect=OSError):
            self.assertEqual(guion.respaldo('x'), '')

    def test_conoce_los_episodios_anteriores_y_solo_las_fichas_elegidas(self):
        with tempfile.TemporaryDirectory() as temporal:
            viejo = Path(temporal) / 'ep03-a'
            viejo.mkdir()
            tomas = [{'escena': 'taller', 'texto': x} for x in ('Abro así', 'Giro así')] + [{'escena': 'celular'}]
            tomas += [{'escena': 'taller', 'texto': 'Remato así'}, {'escena': 'cierre', 'texto': 'fin'}]
            (viejo / 'episodio.json').write_text(json.dumps({'titulo': 'Viejo', 'tomas': tomas}), encoding='utf-8')
            with mock.patch.object(guion, 'pedir_texto', side_effect=OSError) as g:
                self.assertRaises(OSError, guion.crear, 'tema', 4, Path(temporal) / 'ep04-b', '', {'personajes': ['tio', 'rosa']})
        pedido = g.call_args.args[0]
        self.assertIn('Abre: «Abro así» Giro: «Giro así» Remate: «Remato así»', pedido)
        fichas = pedido.split('PERSONAJES\n')[1].split('En «voz»')[0]
        self.assertEqual([x.split(' = ')[0] for x in fichas.strip().splitlines()], ['tio', 'rosa'])

    def test_celebrar_no_es_remate(self):
        self.assertRegex('¡conseguimos maquinista!', guion.RESULTADO)
        self.assertNotRegex('conseguí maquinista y se fue a almorzar.', guion.RESULTADO)

    def test_temas_actuales(self):
        import panel
        for tema in guion.CATALOGO['temas_actuales'].values():
            self.assertEqual(panel.orden({'accion': 'nuevo', 'modo': 'prueba', 'tema': tema})[-1], tema)
        toma = {'id': 'a', 'escena': 'taller', 'voz': 'tio', 'texto': 'Se inundó la calle.', 'tio': {}}
        dice = 'se habla de lluvia'
        self.assertIn(dice, ' '.join(guion._engancha({'tomas': [toma]})).lower())
        self.assertNotIn(dice, ' '.join(guion._engancha({'tomas': [{**toma, 'lugar': 'lluvia'}]})).lower())
        taxi = {**toma, 'texto': 'Paga el taxi.'}
        self.assertIn('se habla del taxi', ' '.join(guion._engancha({'tomas': [taxi]})).lower())
        self.assertNotIn('se habla del taxi', ' '.join(guion._engancha({'tomas': [{**taxi, 'lugar': 'taxi'}]})).lower())

    def test_tendencias_solo_de_titulares_reales_y_sin_personas(self):
        noticias = [('Rosa Pérez no paga el taxi', 'https://a.pe'), ('Lo mismo en otro diario', ''), ('Pavo con césped', '')]
        temas = [{'numero': 1, 'tema': 'Presume un iPhone 18 Pro Max y no paga taxi.'}, {'numero': 2, 'tema': 'Tiene iPhone y no paga el taxi'},
                 {'numero': 9, 'tema': 'Un tema inventado'}, {'numero': 3, 'tema': 'Rosa Pérez cocina pavo'}, {'numero': '3', 'tema': 'Pavo'}, 'nada']
        with mock.patch.object(guion, 'titulares', return_value=noticias), mock.patch.object(guion, 'codex', return_value='Aquí va: ' + json.dumps({'temas': temas})):
            self.assertEqual(guion.tendencias(), [{'tema': 'Presume un iPhone 18 Pro Max y no paga taxi', 'titular': noticias[0][0], 'enlace': 'https://a.pe'}])
        with mock.patch.object(guion, 'titulares', return_value=[]):
            self.assertRaisesRegex(ValueError, 'internet', guion.tendencias)

    def test_una_fuente_caida_no_tumba_las_tendencias(self):
        rss = b'<rss><channel><item><title>Meme  del pavo</title><link>https://a.pe</link></item></channel></rss>'
        with mock.patch.object(guion.urllib.request, 'urlopen', side_effect=[OSError('sin red'), io.BytesIO(rss), io.BytesIO(b'roto')]):
            self.assertEqual(guion.titulares(), [('Meme del pavo', 'https://a.pe')])

    def test_idea_distinta_y_con_reserva_local(self):
        una, otra = 'El dueño presume su celular y no paga; el maquinista se va.', 'La clienta pide cien casacas verdes y nadie entiende cuáles.'
        with mock.patch.object(guion, 'codex', side_effect=[json.dumps({'idea': una}), OSError('sin cupo')]), \
                mock.patch.object(guion, 'respaldo', return_value=json.dumps({'idea': otra})):
            self.assertEqual(guion.idea('No paga el taxi', 'personal', evita=una), otra)
        with mock.patch.object(guion, 'codex', return_value='no puedo'):
            self.assertRaisesRegex(ValueError, 'escríbela tú', guion.idea, 'No paga el taxi', 'personal')
        with mock.patch.object(guion, '_inventa', return_value={'idea': una}) as pide:
            guion.idea('No paga el taxi', 'chamba', elenco=['todista', 'bordadora'], lugares=['taxi'])
            self.assertIn('Todista', pide.call_args[0][0])
            self.assertNotIn('Patronista', pide.call_args[0][0])
        ep = {'viral': {'giro': 'otra'}, 'tomas': [{'id': 'a'}, {'id': 'b'}, {'id': 'c', 'escena': 'celular'}]}
        guion._marcar_giro(ep)
        self.assertEqual(ep['viral']['giro'], 'b')
        ep = {'gancho': ['iPhone 18 Pro Max y sin taxi'], 'descripcion': 'Paga tu taxi.', 'tomas': [{'escena': 'taxi', 'maquina': 'recta', 'rosa': {'pose': 'vuela'}}]}
        guion._ordenar(ep)
        self.assertEqual((ep['tomas'][0]['escena'], ep['tomas'][0]['lugar'], ep['tomas'][0]['maquina'], ep['tomas'][0]['rosa']['pose']), ('taller', 'taxi', 'ninguna', 'libre'))
        self.assertEqual(ep['gancho'], ['iPhone 18 Pro Max', 'y sin taxi'])
        self.assertIn('www.chambatex.pe', ep['descripcion'])
        ep = {'tomas': [{'escena': 'taller', 'texto': 'Busca otra chamba.'}, {'escena': 'cierre', 'texto': '¿Sin maquinista? Mira ChambaTex.'}, {'escena': 'cierre'}]}
        guion._ordenar(ep, 'chamba')
        self.assertEqual(ep['tomas'][1]['texto'], guion.PUENTES['chamba'])
        self.assertEqual(set(guion.PUENTES), set(guion.GUIAS))
        tomas = json.loads(guion._plantilla({'publico': 'chamba', 'personajes': ['rosa', 'maquinista', 'jornalera'], 'lugares': ['galeria', 'taxi']}))
        self.assertEqual(guion._cumple({'tomas': tomas}, {'personajes': ['rosa', 'maquinista', 'jornalera'], 'lugares': ['galeria', 'taxi']}), [])
        cuatro = {'personajes': ['rosa', 'maquinista', 'jornalera', 'vip']}
        self.assertFalse([e for e in guion._cumple({'tomas': json.loads(guion._plantilla({'publico': 'chamba', **cuatro}))}, cuatro) if 'personajes' in e])
        import panel
        self.assertEqual(set(guion.TERMINA), set(guion.GUIAS))
        self.assertRaisesRegex(ValueError, 'tema', panel.inventar, {'tema': ' ', 'publico': 'personal'})
        self.assertRaisesRegex(ValueError, 'captar', panel.inventar, {'tema': 'El calor', 'publico': 'x'})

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
            self.assertRaises(FileNotFoundError, montaje.preparar, BASE, carpeta)  # voz sin su texto: no se graba
            with mock.patch.object(montaje, 'falta', return_value=False), mock.patch.object(montaje, 'leer_musica', lambda m, d: np.full((round(d * 48000), 2), .1)):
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


class VocesDePrueba(unittest.TestCase):
    """Sin cupo de Gemini el video sale como borrador, y nunca se confunde con el final."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name) / 'ep09-x'
        self.carpeta.mkdir()
        self.ep = {'numero': 9, 'titulo': 'X', 'tomas': [{'id': 'a', 'voz': 'tio', 'texto': 'Hola'}, {'id': 'b', 'voz': 'rosa', 'texto': 'Chau'}]}
        for parche in (mock.patch('voces.CUPO', Path(temporal.name) / 'cupo.json'), mock.patch('voces.GUIAS_VOZ', Path(temporal.name) / 'guias'),
                       mock.patch('voces._pedir_prueba', return_value=(b'prueba', None))):
            parche.start()
            self.addCleanup(parche.stop)

    def faltan(self):
        return [t['id'] for t in self.ep['tomas'] if voces.falta(t, self.carpeta)]

    def test_sin_cupo_usa_voces_de_prueba_y_luego_las_finales(self):
        sin_cupo = urllib.error.HTTPError('u', 429, 'cupo', {'retry-after': '20000'}, None)
        with mock.patch.object(voces, 'gemini', side_effect=sin_cupo):
            voces.generar(self.ep, self.carpeta)
        self.assertEqual(self.faltan(), ['a', 'b'])
        self.assertTrue(all(voces.es_prueba(t, self.carpeta) for t in self.ep['tomas']))
        with mock.patch.object(voces, 'gemini') as g:  # mientras no vuelva el cupo, ni pregunta
            voces.generar(self.ep, self.carpeta)
        g.assert_not_called()
        voces.CUPO.unlink()
        with mock.patch.object(voces, '_pedir', return_value=(b'final', None)):
            voces.generar(self.ep, self.carpeta)
        self.assertEqual(self.faltan(), [])
        self.assertFalse(any(voces.es_prueba(t, self.carpeta) for t in self.ep['tomas']))

    def test_al_volver_al_texto_anterior_no_se_paga_otra_voz(self):
        toma = self.ep['tomas'][0]
        with mock.patch.object(voces, '_pedir', side_effect=lambda t: (t['texto'].encode(), None)) as g:
            voces.generar(self.ep, self.carpeta)
            toma['texto'] = 'Otra cosa'
            voces.generar(self.ep, self.carpeta)
            pedidas = g.call_count
            toma['texto'] = 'Hola'
            voces.generar(self.ep, self.carpeta, prueba=True)
            self.assertEqual(g.call_count, pedidas)
        self.assertEqual(self.faltan(), [])
        self.assertEqual(voces.ruta_voz(toma, self.carpeta).read_bytes(), b'Hola')

    def test_si_gemini_se_cuelga_no_espera_por_cada_voz(self):
        with mock.patch.object(voces, '_tardanzas', []), mock.patch.object(voces, 'gemini', side_effect=TimeoutError) as g:
            for toma in self.ep['tomas'] * 3:
                self.assertEqual(voces._pedir(toma), (None, 'Gemini no contesta'))
        self.assertEqual(g.call_count, 2)

    def test_video_anterior_abierto_no_pierde_el_nuevo(self):
        nuevo, destino = self.carpeta / 'en-render.mp4', self.carpeta / 'x.mp4'
        nuevo.write_bytes(b'nuevo')
        real = Path.replace

        def ocupado(ruta, a):
            if a == destino:
                raise PermissionError
            return real(ruta, a)
        with mock.patch.object(Path, 'replace', ocupado), mock.patch.object(video.time, 'sleep'):
            self.assertEqual(video._colocar(nuevo, destino).read_bytes(), b'nuevo')

    @unittest.skipUnless(os.name == 'nt', 'el bloqueo es de Windows')
    def test_dos_trabajos_a_la_vez_no(self):
        import tio
        with mock.patch.object(tio.guion, 'B', self.carpeta):
            primero = tio._bloquear()
            self.assertRaisesRegex(SystemExit, 'otro trabajo', tio._bloquear)
            primero.close()
            tio._bloquear().close()

    def test_borrador_no_gasta_cupo_y_un_texto_nuevo_pide_otra_voz(self):
        with mock.patch.object(voces, '_pedir') as g:
            voces.generar(self.ep, self.carpeta, prueba=True)
        g.assert_not_called()
        self.ep['tomas'][0]['texto'] = 'Otra cosa'
        self.assertFalse(voces.es_prueba(self.ep['tomas'][0], self.carpeta))

    def test_si_tampoco_sale_la_de_prueba_avisa(self):
        with mock.patch('voces._pedir_prueba', return_value=(None, 'sin internet')), self.assertRaisesRegex(SystemExit, 'Tu guion sigue guardado'):
            voces.generar(self.ep, self.carpeta, prueba=True)

    def test_el_borrador_no_pisa_el_final(self):
        final = self.carpeta / 'salida' / 'ep09-x.mp4'
        final.parent.mkdir()
        final.write_bytes(b'final')
        datos = {'fin': 1, 'fps': 30, 'episodio': {**self.ep, 'musica': {'busca': 'x'}}, 'borrador': True}

        def ffmpeg(orden, **_):
            Path(orden[-1]).write_bytes(b'nuevo')
        with mock.patch.object(video, 'ProcessPoolExecutor'), mock.patch.object(video.subprocess, 'run', ffmpeg):
            self.assertEqual(video.grabar(datos, self.carpeta, reemplazar=True), video.ruta_borrador(self.carpeta))
            self.assertEqual(final.read_bytes(), b'final')
            video.grabar({**datos, 'borrador': False}, self.carpeta, reemplazar=True)
        self.assertEqual(final.read_bytes(), b'nuevo')
        self.assertFalse(video.ruta_borrador(self.carpeta).exists())

    def test_el_panel_hace_lo_que_se_elige_y_no_gasta_cupo_a_medias(self):
        import panel
        with mock.patch.object(panel.tio, 'EPISODIOS', self.carpeta.parent), mock.patch.object(panel.tio, 'abrir', return_value=self.ep):
            pedir = lambda modo: panel.orden({'accion': 'producir', 'episodio': 'ep09-x', 'modo': modo})
            for libres, alcanza in ((0, False), (1, False), (2, True), (10, True)):
                with mock.patch.object(panel, 'voces_libres', return_value=libres):
                    self.assertIn('--prueba', pedir('prueba'))
                    if alcanza:
                        self.assertNotIn('--prueba', pedir('real'))
                    else:
                        self.assertRaisesRegex(ValueError, 'video de prueba', pedir, 'real')


if __name__ == '__main__':
    unittest.main()

