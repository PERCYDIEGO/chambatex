"""Voces de los personajes con Gemini. Las que ya existen y no cambiaron no se vuelven a pedir."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import time
import urllib.error
import wave

from guion import B, gemini

MODELO = 'gemini-3.8-flash-tts'
# Voces y descripciones aprobadas por Percy en historico/voz_real: no cambiarlas.
VOCES = {
    'tio': ('Algenib', 'Hombre limeño de 55 años, de barrio popular de Lima, voz algo ronca y cansada, renegón pero cariñoso. '
            'Acento peruano de Lima, marcado y natural, hablando en la vida real, no locutor. '),
    'rosa': ('es-419-assistant-13', 'Mujer limeña de 35 años, dueña de un taller de costura en Gamarra. '
             'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    # Falta que Percy las escuche y las apruebe.
    'cliente': ('Leda', 'Mujer limeña de 28 años, emprendedora con su marca de ropa, ágil y simpática. '
                'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'maquinista': ('Puck', 'Hombre limeño de 30 años, maquinista de Gamarra, pícaro y chambero. '
                   'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
}


def pronunciar(texto):
    return texto.replace('www.chambatex.pe', 'chamba tex punto pe').replace('ChambaTex', 'Chamba, Tex')


GUIAS_VOZ = B / 'voces_guias'


def _publico(toma):
    return (toma.get('celular') or {}).get('guia')


def ruta_voz(toma, carpeta):
    if _publico(toma):  # una sola grabación por público, para todos los episodios
        return GUIAS_VOZ / f'{_publico(toma)}.wav'
    return (carpeta / toma['archivo']).resolve() if toma.get('archivo') else carpeta / 'voces' / f"{toma['id']}.wav"


def _huella(toma):
    datos = [VOCES[toma['voz']], pronunciar(toma['texto']), toma.get('estilo', '')]
    return hashlib.sha256(json.dumps(datos, ensure_ascii=False).encode()).hexdigest()


def _pedir(toma):
    voz, quien = VOCES[toma['voz']]
    datos = {
        'model': MODELO,
        'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': pronunciar(toma['texto']), 'annotations': [
            {'type': 'speech_metadata', 'style': quien + toma.get('estilo', '')}]}]}],
        'response_format': {'type': 'audio'},
        'generation_config': {'speech_config': [{'voice': voz}]},
    }
    for intento in range(4):
        try:
            r = gemini('interactions', datos)
            audio = [c for s in r['steps'] if s['type'] == 'model_output' for c in s['content'] if c['type'] == 'audio'][-1]
            crudo = base64.b64decode(audio['data'])
            if crudo[:4] == b'RIFF':
                return crudo, None
            salida = io.BytesIO()
            with wave.open(salida, 'wb') as wav:
                wav.setparams((1, 2, 24000, 0, 'NONE', ''))
                wav.writeframes(crudo)
            return salida.getvalue(), None
        except urllib.error.HTTPError as error:
            fallo = f'Gemini respondió {error.code}'
            espera = int(error.headers.get('retry-after') or 0)
            if espera > 120:
                fallo = f'se acabó el cupo de voces de Gemini por hoy (vuelve en {espera / 3600:.0f} h)'
            if espera > 120 or (error.code != 429 and error.code < 500):
                break
            if intento < 3:
                time.sleep(30 * (intento + 1))
        except (OSError, KeyError, IndexError, ValueError) as error:
            fallo = type(error).__name__
    return None, fallo


def _registro(toma, carpeta):
    """Archivo de huellas y clave de la toma: el de las guías es común a todos los episodios."""
    return ruta_voz(toma, carpeta).parent / 'huellas.json', _publico(toma) or toma['id']


def _anotadas(registro):
    return json.loads(registro.read_text(encoding='utf-8')) if registro.exists() else {}


def falta(toma, carpeta):
    if not toma.get('voz') or toma.get('archivo'):
        return False
    registro, clave = _registro(toma, carpeta)
    return not ruta_voz(toma, carpeta).exists() or _anotadas(registro).get(clave) != _huella(toma)


def generar(ep, carpeta, rehacer=()):
    con_voz = [t for t in ep['tomas'] if t.get('voz') and not t.get('archivo')]
    desconocidas = set(rehacer) - {t['id'] for t in con_voz}
    if desconocidas:
        raise SystemExit(f'No hay voz que rehacer en: {", ".join(sorted(desconocidas))}.')
    faltan = [t for t in con_voz if t['id'] in rehacer or falta(t, carpeta)]
    fallos = []
    with ThreadPoolExecutor(2) as hilos:
        for toma, (audio, fallo) in zip(faltan, hilos.map(_pedir, faltan)):
            if fallo:
                fallos.append(f"{toma['id']}: {fallo}")
                continue
            ruta, (registro, clave) = ruta_voz(toma, carpeta), _registro(toma, carpeta)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = ruta.with_suffix('.tmp')
            temporal.write_bytes(audio)
            temporal.replace(ruta)
            registro.write_text(json.dumps({**_anotadas(registro), clave: _huella(toma)}, indent=1), encoding='utf-8')
    print(f'Voces: {len(faltan) - len(fallos)} nuevas, {len(con_voz) - len(faltan)} ya estaban.')
    if fallos:
        raise SystemExit('No salieron estas voces: ' + '; '.join(fallos))
