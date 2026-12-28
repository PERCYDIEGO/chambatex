"""Mezcla las voces originales, la cumbia local y los efectos del taller."""

from pathlib import Path
import json
import math
import subprocess
import wave

import numpy as np
from scipy.signal import resample_poly


FUENTE = Path(__file__).resolve().parent
ORIGINALES = FUENTE.parent / 'ep1_v2_fuente' / 'voces'
BIBLIOTECA = FUENTE.parents[4] / 'recursos' / 'musica' / 'cumbia_peruana'
FRECUENCIA = 48000
FPS = 30


def leer_dialogo(cortes):
    partes = []
    for archivo, desde, hasta in cortes:
        with wave.open(str(ORIGINALES / archivo)) as entrada:
            frecuencia = entrada.getframerate()
            señal = np.frombuffer(entrada.readframes(entrada.getnframes()), dtype='<i2')
        limite = int(hasta * frecuencia) if hasta is not None else len(señal)
        señal = señal[int(desde * frecuencia):limite].astype(np.float32) / 32768
        factor = math.gcd(FRECUENCIA, frecuencia)
        señal = resample_poly(señal, FRECUENCIA // factor, frecuencia // factor)
        margen = min(round(.013 * FRECUENCIA), len(señal) // 2)
        señal[:margen] *= np.linspace(0, 1, margen)
        señal[-margen:] *= np.linspace(1, 0, margen)
        partes.append(señal)
        partes.append(np.zeros(round(.16 * FRECUENCIA), dtype=np.float32))
    voz = np.concatenate(partes[:-1])
    rms = np.sqrt(np.mean(voz ** 2))
    return np.tanh(voz * min(.132 / rms, 4.5))


def organizar_dialogo(dialogo, tomas):
    tiempos = {}
    pistas = {}

    def frase(id, inicio):
        voz = tomas[id]
        fin = inicio + len(voz) / FRECUENCIA
        ventanas = np.array_split(voz, math.ceil(len(voz) * FPS / FRECUENCIA))
        potencia = np.sqrt([np.mean(v ** 2) for v in ventanas])
        techo = max(.02, np.percentile(potencia, 96))
        pistas[id] = {
            'inicio': round(inicio, 4), 'fin': round(fin, 4), 'voz': dialogo[id]['voz'],
            'envolvente': np.minimum(1, potencia / techo).round(2).tolist(),
        }
        subtitulos = dialogo[id]['subtitulos']
        pesos = [len(texto) for texto in subtitulos]
        marcas = np.cumsum([0] + pesos) / sum(pesos) * (fin - inicio) + inicio
        pistas[id]['subtitulos'] = [
            {'texto': texto, 'inicio': round(a, 3), 'fin': round(b, 3)}
            for texto, a, b in zip(subtitulos, marcas, marcas[1:])
        ]
        return fin

    tiempos['averia'] = .86
    frase('aviso', 1.22)
    frase('apuro', 5.42)
    tiempos['salto'] = 8.18
    tiempos['aterrizaje'] = 8.88
    confia = frase('entrada', 9.02) + .27
    tiempos['intento'] = frase('confianza', confia) + .33
    tiempos['clac'] = tiempos['intento'] + .98
    responde = frase('remate', tiempos['clac'] + .46) + .24
    tiempos['bolsillo'] = frase('reaccion', responde) + .12
    tiempos['agarre'] = tiempos['bolsillo'] + .70
    fin_secreta = frase('secreta', tiempos['bolsillo'] + .39)
    tiempos['celular'] = max(tiempos['agarre'] + .9, fin_secreta + .14)
    inicio_buscar = tiempos['celular'] + .55
    fin_buscar = frase('buscar', inicio_buscar)
    tiempos['foco'] = inicio_buscar + .48
    tiempos['busqueda'] = inicio_buscar + .86
    tiempos['ficha'] = max(tiempos['busqueda'] + 1.25, fin_buscar - .48)
    tiempos['chat'] = max(tiempos['ficha'] + 1.68, fin_buscar + .20)
    tiempos['envio'] = tiempos['chat'] + 1.12
    tiempos['mensaje'] = tiempos['envio'] + 1.82
    tiempos['regreso'] = tiempos['mensaje'] + 2.48
    fin_respuesta = frase('respuesta', tiempos['regreso'] + .20)
    tiempos['outro'] = frase('celebra', fin_respuesta + .17) + .17
    fin_cierre = frase('cierre', tiempos['outro'] + .24)
    tiempos['pista'] = fin_cierre + .17
    tiempos['fin'] = math.ceil((tiempos['pista'] + 1.95) * FPS) / FPS
    return {k: round(v, 4) for k, v in tiempos.items()}, pistas


def musica_local(duracion):
    coincidencias = list(BIBLIOTECA.rglob('*Los Mirlos - Sonido Amazonico.mp3'))
    if len(coincidencias) != 1:
        raise FileNotFoundError('Debe haber una pista local «Sonido amazónico» de Los Mirlos')
    resultado = subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-i', str(coincidencias[0]), '-t', str(duracion),
        '-map', '0:a:0', '-ar', str(FRECUENCIA), '-ac', '2', '-f', 'f32le', '-'
    ], check=True, capture_output=True)
    return np.frombuffer(resultado.stdout, dtype='<f4').reshape(-1, 2)


def mezclar(tiempos, pistas, tomas):
    n = round(tiempos['fin'] * FRECUENCIA)
    mezcla = np.zeros((n, 2), dtype=np.float32)
    eje = np.arange(n, dtype=np.float32) / FRECUENCIA
    gana = np.full(n, .73, dtype=np.float32)

    def poner(muestras, segundo, nivel=1):
        desde = round(segundo * FRECUENCIA)
        hasta = min(n, desde + len(muestras))
        mezcla[desde:hasta] += (muestras[:hasta-desde] * nivel)[:, None]

    for id, info in pistas.items():
        poner(tomas[id], info['inicio'])
        baja = np.clip((eje - info['inicio'] + .19) / .19, 0, 1)
        sube = np.clip((info['fin'] + .20 - eje) / .20, 0, 1)
        gana = np.minimum(gana, .73 - .45 * np.minimum(baja, sube))

    for evento, ancho in [('averia', .30), ('clac', .53), ('pista', .36)]:
        cerca = np.abs(eje - tiempos[evento] - .05)
        gana *= 1 - .80 * np.clip(1 - cerca / ancho, 0, 1)

    musica = musica_local(tiempos['fin'])[:n]
    volumen = .124 / np.sqrt(np.mean(musica ** 2))
    entrada = np.clip(eje / .58, 0, 1)
    salida = np.clip((tiempos['fin'] - eje) / 1.25, 0, 1)
    mezcla[:len(musica)] += musica * (gana * volumen * entrada * salida)[:len(musica), None]

    rng = np.random.default_rng(217)

    def golpe(segundos=.22, frecuencia=168, metal=False):
        t = np.arange(round(segundos * FRECUENCIA), dtype=np.float32) / FRECUENCIA
        impulso = rng.standard_normal(len(t)) * np.exp(-t * (62 if metal else 45))
        cuerpo = np.sin(t * (2 * np.pi * frecuencia)) * np.exp(-t * 19)
        return .57 * impulso + .45 * cuerpo

    for instante in np.arange(.07, tiempos['averia']-.08, .068):
        poner(golpe(.068, 104), instante, .097)
    poner(golpe(.34, 183, True), tiempos['averia'], .26)
    poner(golpe(.29, 72), tiempos['aterrizaje'], .16)
    poner(golpe(.38, 248, True), tiempos['clac'], .35)
    poner(golpe(.09, 495), tiempos['chat'], .12)
    poner(golpe(.10, 620), tiempos['envio'], .088)
    poner(golpe(.18, 910), tiempos['mensaje'], .13)
    poner(golpe(.15, 175), tiempos['pista'] + .12, .057)

    pico = max(float(np.max(np.abs(mezcla))) / .89, 1.0)
    pcm = np.round(mezcla / pico * 32767).astype('<i2')
    with wave.open(str(FUENTE / 'mezcla.wav'), 'wb') as wav:
        wav.setparams((2, 2, FRECUENCIA, 0, 'NONE', ''))
        wav.writeframes(pcm.tobytes())


def main():
    dialogo = json.loads((FUENTE / 'dialogo.json').read_text(encoding='utf-8'))
    tomas = {id: leer_dialogo(info['cortes']) for id, info in dialogo.items()}
    tiempos, pistas = organizar_dialogo(dialogo, tomas)
    mezclar(tiempos, pistas, tomas)
    datos = {'motivos': tiempos, 'pistas': pistas, 'fps': FPS}
    (FUENTE / 'tiempos.js').write_text('const MONTAJE = ' + json.dumps(datos, ensure_ascii=False) + ';\n', encoding='utf-8')
    print(json.dumps(tiempos, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
