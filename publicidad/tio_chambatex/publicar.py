"""Lanzar un episodio por Facebook, WhatsApp y TikTok con las cuentas y sesiones del monitor-scraping.

El monitor pone la cuenta, la sesión, los grupos y los topes; aquí solo se elige el video, su texto y la red."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

import guion
import tio

MONITOR = Path(os.environ.get('MONITOR_SCRAPING') or r'D:\proyectos\monitor-scraping')
API = 'http://127.0.0.1:8095/api/publicidad'
CAMPANA = 'chambatex-video'
# El monitor publica con los archivos de la carpeta principal, no con los de esta copia de trabajo
RAIZ = Path(str(guion.B).split(f'{os.sep}.claude{os.sep}')[0]) if f'{os.sep}.claude{os.sep}' in str(guion.B) else guion.B.parents[1]
PESOS = RAIZ / 'publicidad' / 'pesos.json'
TEXTOS = RAIZ / 'publicidad' / 'tiktok' / 'textos.json'
PAGINA = RAIZ / 'publicidad' / 'estado_pagina_facebook.json'
DESTINOS = ('reel', 'historia')
REDES = {'pagina': 'Facebook (página)', 'facebook': 'Facebook (grupos)', 'whatsapp': 'WhatsApp', 'tiktok': 'TikTok'}
ENLACE = 'www.chambatex.pe'
LARGO = {'mensaje': 1500, 'tiktok': 2000}


def _leer(ruta):
    return json.loads(ruta.read_text(encoding='utf-8'))


def _guardar(ruta, datos):
    """Respaldo del día y cambio de una sola vez: los envíos automáticos leen estos archivos."""
    respaldo = ruta.with_name(f'{ruta.name}.bak.{time.strftime("%Y%m%d")}')
    if not respaldo.exists():
        shutil.copy2(ruta, respaldo)
    temporal = ruta.with_name(ruta.name + '.tmp')
    temporal.write_bytes(json.dumps(datos, ensure_ascii=False, indent=2).replace('\n', '\r\n').encode('utf-8'))
    os.replace(temporal, ruta)


def _aprobados():
    """{número: (video, episodio)} de los episodios con video real que Percy ya aprobó."""
    try:
        ultimo = _leer(tio.EPISODIOS / '.revision.json')
    except FileNotFoundError:
        ultimo = {}
    salida = {}
    for carpeta in sorted(tio.EPISODIOS.glob('ep*')):
        numero = tio._folio(carpeta)
        mp4 = Path(ultimo['video_aprobado']) if ultimo.get('aprobado') == numero else carpeta / 'salida' / f'{carpeta.name}.mp4'
        if numero < tio.siguiente() and mp4.is_file():
            salida[numero] = mp4, guion.completar(_leer(carpeta / 'episodio.json'))
    return salida


def videos():
    """Lo que se puede publicar, del último al primero: ya registrado en la publicidad o aprobado en el panel."""
    textos, datos, lista = _leer(TEXTOS), _leer(PESOS), {}
    for v in datos['videos']:
        if (n := re.fullmatch(r'tio_ep(\d+)', v['id'])) and Path(v['ruta']).is_file():
            lista[int(n[1])] = {'id': v['id'], 'numero': int(n[1]), 'titulo': '', 'ruta': v['ruta'], 'mensaje': v.get('mensaje') or '', 'registrado': True,
                                'automatico': any((pesos or {}).get(v['id']) for pesos in datos['pesos'].values())}
    for numero, (mp4, ep) in _aprobados().items():
        antes = lista.get(numero, {})
        lista[numero] = {'id': f'tio_ep{numero}', 'numero': numero, 'titulo': ep['titulo'], 'ruta': str(mp4), 'mensaje': antes.get('mensaje') or ep.get('descripcion') or '',
                         'registrado': antes.get('ruta') == str(mp4), 'automatico': antes.get('automatico', False)}
    for v in lista.values():
        v['titulo'] = v['titulo'] or re.sub(r'^\W+|\*', '', v['mensaje'].split('\n')[0])
        v['tiktok'] = textos.get(Path(v['ruta']).stem) or textos.get(v['id']) or v['mensaje'].replace('*', '')
    return [lista[n] for n in sorted(lista, reverse=True)]


def _en_pagina():
    try:
        return _leer(PAGINA)
    except FileNotFoundError:
        return {}


def faltan_en_pagina(video):
    """Reel e historia que este episodio todavía no intentó."""
    return [d for d in DESTINOS if d not in _en_pagina().get(video, {})]


def anotar_pagina(video, destino, ok=False, enlace=''):
    """Se anota antes de tocar Publicar: si algo se corta, no sale dos veces."""
    datos = _en_pagina()
    datos.setdefault(video, {})[destino] = {'cuando': time.strftime('%Y-%m-%d %H:%M'), 'ok': ok, 'enlace': enlace}
    temporal = PAGINA.with_name(PAGINA.name + '.tmp')
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporal, PAGINA)


def por_aprobar():
    """El episodio en revisión, si ya tiene su video real al día."""
    carpeta = tio.en_revision()
    mp4 = carpeta and carpeta / 'salida' / f'{carpeta.name}.mp4'
    if not mp4 or not mp4.is_file() or mp4.stat().st_mtime_ns < (carpeta / 'episodio.json').stat().st_mtime_ns:
        return None
    return {'episodio': carpeta.name, 'numero': tio._folio(carpeta), 'titulo': _leer(carpeta / 'episodio.json').get('titulo') or ''}


def _red(red, r):
    # «Ya se subieron todos» habla de la lista del monitor, no del episodio elegido aquí
    frenos = [b for b in r.get('bloqueos') or [] if not b.startswith('Ya se subieron')]
    hoy, sesion = r.get('hoy') or {}, r.get('sesion') == 'activa'
    lista, motivo = bool(r.get('cupo_ahora')) and not frenos and r.get('semaforo') == 'lista', r.get('motivo') or ''
    # La pausa de TikTok es de sus envíos automáticos: el episodio elegido aquí sí sale. La pausa general no se salta
    if red == 'tiktok':
        frenos = [b for b in frenos if 'campaña está pausada' not in b]
    a_mano = r.get('bloqueos') or r.get('semaforo') == 'pausada'
    if red == 'tiktok' and a_mano and not frenos and 'Toda la publicidad' not in motivo and sesion and hoy.get('hechos', 0) < hoy.get('tope', 0):
        lista, motivo = '08:00' <= time.strftime('%H:%M') < '21:00', 'Lista para un video nuevo.'
        if not lista:
            motivo = 'Solo se publica entre las 08:00 y las 21:00.'
    elif red == 'tiktok' and frenos and 'Toda la publicidad' not in motivo:
        motivo = frenos[0]
    if r.get('en_marcha'):
        lista, motivo = False, 'El monitor está publicando ahora en esta red. Espera a que termine.'
    return {'id': red, 'nombre': REDES[red], 'cuenta': r.get('cuenta_nombre') or 'Sin cuenta', 'sesion': sesion, 'lista': lista, 'motivo': motivo,
            'pausada': r.get('semaforo') == 'pausada' and not lista and motivo not in frenos, 'frenos': [b for b in frenos if 'pausada' not in b and b not in motivo],
            'hechos': hoy.get('hechos', 0), 'tope': hoy.get('tope', 0), 'cupo': r.get('cupo_ahora') or 0, 'minutos': r.get('minutos_aprox') or 0}


def _red_pagina(fb):
    """La página usa la misma cuenta que los grupos, pero no sus topes ni descansos: cada episodio sale una vez."""
    frenos = [b for b in fb.get('bloqueos') or [] if 'campaña está pausada' not in b and 'grupos' not in b]
    general, abierto = 'Toda la publicidad' in (fb.get('motivo') or ''), '08:00' <= time.strftime('%H:%M') < '21:00'
    motivo = ('Toda la publicidad está en pausa.' if general else 'El monitor está publicando ahora en Facebook. Espera a que termine.' if fb.get('en_marcha')
              else frenos[0] if frenos else '' if abierto else 'Solo se publica entre las 08:00 y las 21:00.')
    return {'id': 'pagina', 'nombre': REDES['pagina'], 'cuenta': fb.get('cuenta_nombre') or 'Sin cuenta', 'sesion': fb.get('sesion') == 'activa',
            'lista': not motivo, 'motivo': motivo or 'Lista.', 'pausada': general, 'frenos': [], 'hechos': 0, 'tope': 0, 'cupo': 0, 'minutos': 0}


def redes():
    with urllib.request.urlopen(API, timeout=20) as r:
        campanas = json.load(r)['campanas']
    propias = next(c for c in campanas if c['id'] == CAMPANA)['redes']
    return [_red_pagina(propias['facebook']) if red == 'pagina' else _red(red, propias[red]) for red in REDES if red in propias or red == 'pagina' and 'facebook' in propias]


def estado():
    try:
        lista, aviso = redes(), ''
    except (OSError, ValueError, KeyError, StopIteration):
        lista, aviso = [], 'El monitor está cerrado o no responde. Ábrelo y toca «Actualizar».'
    return {'videos': [{**{k: x for k, x in v.items() if k != 'ruta'}, 'pagina': faltan_en_pagina(v['id'])} for v in videos()], 'aprobar': por_aprobar(), 'redes': lista, 'aviso': aviso, 'largo': LARGO}


def aprobar(episodio):
    listo = por_aprobar()
    if not listo or listo['episodio'] != episodio:
        raise ValueError('Ese episodio no tiene un video real por aprobar.')
    tio.aprobar(listo['numero'])


def pedido(d):
    """Lo elegido en la página, revisado. El campo del error dice junto a qué se muestra."""
    def mal(texto, campo):
        error = ValueError(texto)
        error.campo = campo
        return error
    v = next((v for v in videos() if v['id'] == d.get('video')), None)
    if not v:
        raise mal('Elige un episodio de la lista.', '')
    elegidas = d.get('redes')
    if not isinstance(elegidas, list) or not elegidas or any(r not in REDES for r in elegidas):
        raise mal('Marca al menos una red.', 'redes')
    if type(d.get('real')) is not bool:
        raise mal('Elige si es prueba o publicación.', '')
    textos = {}
    for campo, usan in (('mensaje', {'facebook', 'pagina', 'whatsapp'}), ('tiktok', {'tiktok'})):
        texto = str(d.get(campo) or '').replace('\r\n', '\n').strip()
        if d['real'] and usan & set(elegidas):
            if ENLACE not in texto:
                raise mal(f'Falta el enlace {ENLACE} en el texto.', campo)
            if len(texto) > LARGO[campo]:
                raise mal(f'El texto es muy largo: máximo {LARGO[campo]} letras.', campo)
            textos[campo] = texto
    return {'video': v, 'redes': [r for r in REDES if r in elegidas], 'real': d['real'], 'textos': textos}


def registrar(p):
    """Deja el video en las listas que lee el monitor. En una prueba no toca los textos que ya estaban."""
    v, textos = p['video'], p['textos']
    if not v['registrado'] or textos.get('mensaje', v['mensaje']) != v['mensaje']:
        datos = _leer(PESOS)
        ficha = next((x for x in datos['videos'] if x['id'] == v['id']), None)
        if not ficha:
            ficha = {'id': v['id'], 'mensaje': v['mensaje'], 'temas': []}
            datos['videos'].append(ficha)
            # Todo video necesita peso o los envíos automáticos se caen; con 0 no lo eligen por su cuenta
            for pesos in datos['pesos'].values():
                pesos[v['id']] = 0
        ficha['ruta'] = v['ruta']
        ficha['mensaje'] = textos.get('mensaje', ficha['mensaje'])
        _guardar(PESOS, datos)
    if 'tiktok' in p['redes']:
        clave, guardados = Path(v['ruta']).stem, _leer(TEXTOS)
        texto = textos.get('tiktok') or guardados.get(clave) or v['tiktok']
        if guardados.get(clave) != texto:
            _guardar(TEXTOS, {**guardados, clave: texto})


def lanzar(red, video, real):
    """Una red, con el lanzador del monitor. Devuelve {clase, texto}: ok, aviso (no salió, pero nada se rompió) o mal."""
    python = Path(sys.executable).with_name('python.exe' if os.name == 'nt' else Path(sys.executable).name)
    orden = [str(python), '-X', 'utf8', 'ejecutar_publicidad.py', CAMPANA, '--red', red, '--video', video['ruta'] if red == 'tiktok' else video['id'], '--json']
    if red == 'pagina':
        orden = [str(python), '-X', 'utf8', str(Path(__file__).with_name('pagina_facebook.py')), video['id']]
    r = subprocess.run(orden + ['--real'] * real, cwd=MONITOR, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        if red == 'pagina':
            return contar_pagina(json.loads(r.stdout.strip().splitlines()[-1]), real)
        datos = json.loads(r.stdout[r.stdout.index('{'):])
        return contar(red, (datos.get('resultados') or [datos])[0], real)
    except (ValueError, IndexError, TypeError):
        detalle = (r.stderr or r.stdout).strip().splitlines()[-1:] or ['sin detalle']
        return {'clase': 'mal', 'texto': f'El monitor no pudo responder ({detalle[0][:200]}). Revisa la red antes de repetir: pudo haber salido.' if real else f'El monitor no pudo responder ({detalle[0][:200]}).'}


def contar_pagina(r, real):
    destinos = r.get('destinos') or {}
    if not destinos:
        return {'clase': 'mal' if real else 'aviso', 'texto': f"{'No se publicó.' if real else 'Hoy no saldría.'} {r.get('motivo') or ''}".strip()}
    partes = []
    for d, x in destinos.items():
        if x['ok']:
            partes.append(f"{d.capitalize()}: {'publicado' if d == 'reel' else 'publicada'}." if real else f'{d.capitalize()}: saldría bien.')
        else:
            partes.append(f"{d.capitalize()}: {'no se pudo confirmar, revisa la página antes de repetir' if x.get('intentado') else 'no salió' if real else 'falló'}. {x['texto']}")
    return {'clase': 'ok' if all(x['ok'] for x in destinos.values()) else 'mal', 'texto': ' '.join(partes)}


def contar(red, r, real):
    bien, fallos, plan, motivo = r.get('ok') or 0, r.get('fallos') or 0, r.get('plan') or [], (r.get('motivo') or '').strip()
    grupos = lambda n: 'un video' if red == 'tiktok' else f'{n} grupo' + 's' * (n != 1)
    if fallos or real and not bien:
        texto = f'Salió en {grupos(bien)} y falló en {fallos}.' if bien else 'No se publicó.' if real else 'La prueba falló.'
        return {'clase': 'mal', 'texto': f'{texto} {motivo}'.strip()}
    if real:
        return {'clase': 'ok', 'texto': ('Publicado.' if red == 'tiktok' else f'Publicado en {grupos(bien)}.') + (f' {motivo}' if motivo else '')}
    if motivo or not plan:
        return {'clase': 'aviso', 'texto': f'Hoy no saldría. {motivo}'.strip()}
    return {'clase': 'ok', 'texto': 'Saldría bien.' if red == 'tiktok' else f'Saldría en {grupos(len(plan))}: {", ".join(plan)}.'}
