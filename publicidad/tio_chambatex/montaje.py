"""Calcula los tiempos a partir de las voces y mezcla voces, cumbia y efectos."""

import json
import math
from pathlib import Path
import subprocess
import wave

import numpy as np
from scipy.signal import resample_poly

from guion import MUSICA, QUIENES, partir_subtitulos
from voces import es_prueba, falta, pronunciar, ruta_prueba, ruta_voz

FRECUENCIA = 48000
FPS = 30
ENTRADA_VOZ = .12


def leer_voz(ruta):
    with wave.open(str(ruta)) as entrada:
        if entrada.getsampwidth() != 2:
            raise ValueError(f'{ruta.name}: la voz debe ser WAV de 16 bits.')
        frecuencia, canales = entrada.getframerate(), entrada.getnchannels()
        voz = np.frombuffer(entrada.readframes(entrada.getnframes()), dtype='<i2').reshape(-1, canales).mean(1) / 32768
    factor = math.gcd(FRECUENCIA, frecuencia)
    voz = resample_poly(voz, FRECUENCIA // factor, frecuencia // factor).astype(np.float32)
    suena = np.flatnonzero(np.abs(voz) > .012)
    if not len(suena):
        raise ValueError(f'{ruta.name}: la voz está en silencio.')
    voz = voz[max(0, suena[0] - 960):suena[-1] + 2880].copy()
    margen = min(624, len(voz) // 2)
    voz[:margen] *= np.linspace(0, 1, margen)
    voz[-margen:] *= np.linspace(1, 0, margen)
    return np.tanh(voz * min(.132 / np.sqrt(np.mean(voz ** 2)), 4.5))


def organizar(tomas, voces):
    salida, reloj = [], 0.0
    for toma in tomas:
        voz, inicio = voces.get(toma['id']), reloj
        habla = inicio + ENTRADA_VOZ
        info = {'id': toma['id'], 'inicio': inicio, 'voz_inicio': habla, 'voz_fin': habla, 'envolvente': [], 'subtitulos': []}
        fin = inicio + toma.get('duracion', 0)
        if voz is not None:
            calla = habla + len(voz) / FRECUENCIA
            potencia = np.sqrt([np.mean(v ** 2) for v in np.array_split(voz, math.ceil(len(voz) * FPS / FRECUENCIA))])
            info['voz_fin'] = calla
            info['envolvente'] = np.minimum(1, potencia / max(.02, np.percentile(potencia, 96))).round(2).tolist()
            pasos = (toma.get('celular') or {}).get('pasos')
            frases = [p['dice'] for p in pasos] if pasos else [toma['texto']]  # un subtítulo nunca mezcla dos pasos
            textos = toma.get('subtitulos') or [x for frase in frases for x in partir_subtitulos(frase)]
            marcas = np.cumsum([0] + [len(x) for x in textos]) / sum(map(len, textos)) * (calla - habla) + habla
            info['subtitulos'] = [{'texto': x, 'inicio': round(float(a), 3), 'fin': round(float(b), 3)}
                                  for x, a, b in zip(textos, marcas, marcas[1:])]
            if pasos:  # cada pantalla cambia cuando la voz pasa al siguiente paso
                largos = [len(pronunciar(p['dice'])) for p in pasos]
                saltos = np.cumsum([0] + largos[:-1]) / sum(largos) * (calla - habla) + habla
                info['pasos'] = [{**p, 'inicio': round(float(s), 3)} for p, s in zip(pasos, saltos)]
                info['datos'] = toma['celular']['datos']
                fin = max(fin, saltos[-1] + 4.2)  # el mensaje se envía, llega la respuesta y se alcanza a leer
            fin = max(fin, calla + (2.2 if toma is tomas[-1] and toma['escena'] == 'cierre' else toma.get('pausa', .25)))
        if toma['escena'] == 'celular' and 'pasos' not in info:
            fin = max(fin, inicio + (6.5 if toma['celular'].get('chat') else 3.0))
        info['fin'] = reloj = math.ceil(fin * FPS - 1e-6) / FPS
        salida.append(info)
    return salida, reloj


def cancion(busca):
    encontradas = [r for r in Path(MUSICA['biblioteca']).rglob('*.mp3') if busca.lower() in r.name.lower()]
    if len(encontradas) != 1:
        raise FileNotFoundError(f'Debe haber exactamente un MP3 con «{busca}» en {MUSICA["biblioteca"]}; hay {len(encontradas)}.')
    return encontradas[0]


def leer_musica(musica, duracion):
    crudo = subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-stream_loop', '-1', '-ss', str(musica.get('desde') or 0), '-i', str(cancion(musica['busca'])),
        '-t', str(duracion), '-map', '0:a:0', '-ar', str(FRECUENCIA), '-ac', '2', '-f', 'f32le', '-',
    ], check=True, capture_output=True).stdout
    return np.frombuffer(crudo, dtype='<f4').reshape(-1, 2)


def _golpe(segundos, frecuencia, metal=False):
    t = np.arange(round(segundos * FRECUENCIA)) / FRECUENCIA
    ruido = np.random.default_rng(217).standard_normal(len(t)) * np.exp(-t * (62 if metal else 45))
    return .57 * ruido + .45 * np.sin(t * 2 * np.pi * frecuencia) * np.exp(-t * 19)


def _notas(frecuencias, paso, caida):
    nota = round(.9 * FRECUENCIA)
    salto = round(paso * FRECUENCIA)
    salida, t = np.zeros(nota + salto * len(frecuencias)), np.arange(nota) / FRECUENCIA
    for i, f in enumerate(frecuencias):
        salida[i * salto:i * salto + nota] += (np.sin(t * 2 * np.pi * f) + .3 * np.sin(t * 4 * np.pi * f)) * np.exp(-t * caida)
    return salida


EFECTOS = {
    'clac': (lambda: _golpe(.38, 248, True), .35),
    'calor': (lambda: _notas([523, 466, 392], .16, 5), .05),
    'golpe': (lambda: _golpe(.29, 72), .24),
    'brillo': (lambda: _notas([1568, 2093, 2637], .09, 7), .055),
    'magia': (lambda: _notas([784, 988, 1175, 1568, 1976], .07, 6), .055),
    'tristeza': (lambda: _notas([392, 311], .34, 4), .09),
}


def mezclar(tomas, tiempos, voces, fin, musica):
    n = round(fin * FRECUENCIA)
    mezcla, eje, gana = np.zeros((n, 2)), np.arange(n) / FRECUENCIA, np.full(n, .73)

    def poner(muestras, segundo, nivel=1):
        desde = round(segundo * FRECUENCIA)
        hasta = min(n, desde + len(muestras))
        mezcla[desde:hasta] += (muestras[:hasta - desde] * nivel)[:, None]

    def efecto(nombre, segundo):
        sonido, nivel = EFECTOS[nombre]
        poner(sonido(), segundo, nivel)

    for toma, info in zip(tomas, tiempos):
        if toma['id'] in voces:
            poner(voces[toma['id']], info['voz_inicio'])
            baja = np.clip((eje - info['voz_inicio'] + .19) / .19, 0, 1)
            sube = np.clip((info['voz_fin'] + .20 - eje) / .20, 0, 1)
            gana = np.minimum(gana, .73 - .45 * np.minimum(baja, sube))
        if toma.get('efecto'):
            efecto(toma['efecto'], info['inicio'] + .1)
        if toma['escena'] == 'taller' and any((toma.get(q) or {}).get('accion') in ('salta', 'cae') for q in QUIENES):
            efecto('golpe', info['inicio'] + .55)

    pista = leer_musica(musica, fin)[:n]
    volumen = .124 / max(1e-4, np.sqrt(np.mean(pista ** 2)))
    curva = gana * volumen * np.clip(eje / .58, 0, 1) * np.clip((fin - eje) / 1.25, 0, 1)
    mezcla[:len(pista)] += pista * curva[:len(pista), None]
    return np.round(mezcla / max(np.abs(mezcla).max() / .89, 1) * 32767).astype('<i2')


def _voz_de_ensayo(toma):
    n = round(max(.8, len(pronunciar(toma['texto'])) / 15) * FRECUENCIA)
    return (.1 * np.abs(np.sin(np.arange(n) / FRECUENCIA * 14))).astype(np.float32)


def preparar(ep, carpeta, ensayo=False):
    """Con ensayo=True las voces que faltan se imitan en silencio: sirve para ver las muestras sin gastar cupo."""
    tomas = ep['tomas']
    prueba = [t['id'] for t in tomas if es_prueba(t, carpeta)]
    sin_voz = [t['id'] for t in tomas if ensayo and falta(t, carpeta) and t['id'] not in prueba]
    viejas = [t['id'] for t in tomas if not ensayo and falta(t, carpeta) and t['id'] not in prueba]
    if viejas:  # sin voz, o con la de un texto que ya cambió
        raise FileNotFoundError(', '.join(viejas))
    voces = {t['id']: _voz_de_ensayo(t) if t['id'] in sin_voz else leer_voz((ruta_prueba if t['id'] in prueba else ruta_voz)(t, carpeta))
             for t in tomas if t.get('voz')}
    tiempos, fin = organizar(tomas, voces)
    salida = carpeta / 'salida'
    salida.mkdir(parents=True, exist_ok=True)
    if sin_voz:
        print(f'Ensayo: faltan {len(sin_voz)} voces ({", ".join(sin_voz)}); los tiempos son aproximados.')
    else:
        pcm = mezclar(tomas, tiempos, voces, fin, ep['musica'])
        with wave.open(str(salida / 'mezcla.wav'), 'wb') as wav:
            wav.setparams((2, 2, FRECUENCIA, 0, 'NONE', ''))
            wav.writeframes(pcm.tobytes())
    datos = {'fps': FPS, 'fin': fin, 'episodio': ep, 'tomas': tiempos, 'borrador': bool(prueba)}
    (salida / 'tiempos.js').write_text('const MONTAJE = ' + json.dumps(datos, ensure_ascii=False) + ';\n', encoding='utf-8')
    print(f'Montaje: {fin:.1f} segundos, {len(tomas)} tomas, música «{ep["musica"]["busca"]}».')
    return datos
