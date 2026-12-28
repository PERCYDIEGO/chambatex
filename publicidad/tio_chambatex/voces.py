"""Voces del Tío y de Rosa con Gemini. Las que ya existen y no cambiaron no se vuelven a pedir."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import time
import urllib.error
import wave

from guion import gemini

MODELO = 'gemini-3.8-flash-tts'
# Voces y descripciones aprobadas por Percy en historico/voz_real: no cambiarlas.
VOCES = {
    'tio': ('Algenib', 'Hombre limeño de 55 años, de barrio popular de Lima, voz algo ronca y cansada, renegón pero cariñoso. '
            'Acento peruano de Lima, marcado y natural, hablando en la vida real, no locutor. '),
    'rosa': ('es-419-assistant-13', 'Mujer limeña de 35 años, dueña de un taller de costura en Gamarra. '
             'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
}


def pronunciar(texto):
    return texto.replace('www.chambatex.pe', 'chamba tex punto pe').replace('ChambaTex', 'Chamba, Tex')


def ruta_voz(toma, carpeta):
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


def generar(ep, carpeta, rehacer=()):
    destino = carpeta / 'voces'
    destino.mkdir(parents=True, exist_ok=True)
    registro = destino / 'huellas.json'
    huellas = json.loads(registro.read_text(encoding='utf-8')) if registro.exists() else {}
    con_voz = [t for t in ep['tomas'] if t.get('voz') and not t.get('archivo')]
    desconocidas = set(rehacer) - {t['id'] for t in con_voz}
    if desconocidas:
        raise SystemExit(f'No hay voz que rehacer en: {", ".join(sorted(desconocidas))}.')
    faltan = [t for t in con_voz if t['id'] in rehacer or not ruta_voz(t, carpeta).exists() or huellas.get(t['id']) != _huella(t)]
    fallos = []
    with ThreadPoolExecutor(2) as hilos:
        for toma, (audio, fallo) in zip(faltan, hilos.map(_pedir, faltan)):
            if fallo:
                fallos.append(f"{toma['id']}: {fallo}")
                continue
            temporal = destino / f"{toma['id']}.tmp"
            temporal.write_bytes(audio)
            temporal.replace(ruta_voz(toma, carpeta))
            huellas[toma['id']] = _huella(toma)
            registro.write_text(json.dumps(huellas, indent=1), encoding='utf-8')
    print(f'Voces: {len(faltan) - len(fallos)} nuevas, {len(con_voz) - len(faltan)} ya estaban.')
    if fallos:
        raise SystemExit('No salieron estas voces: ' + '; '.join(fallos))
