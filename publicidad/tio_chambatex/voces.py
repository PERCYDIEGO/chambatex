"""Voces de los personajes con Gemini. Las que ya existen y no cambiaron no se vuelven a pedir.

Si Gemini no da una voz, se usa una de prueba y el video sale como borrador."""

import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import io
import json
import shutil
import subprocess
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
    'todista': ('Charon', 'Hombre limeño de 62 años, maquinista antiguo de Gamarra, voz grave y pausada, sobrado y zalamero. '
                'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'habilitador': ('Fenrir', 'Joven limeño de 18 años, ayudante de taller, voz clara, rápida y llena de entusiasmo. '
                    'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'ronoso': ('Algieba', 'Hombre limeño de 50 años, comerciante regateador, quejoso y teatral. '
               'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'vip': ('Schedar', 'Hombre limeño de 42 años, dueño de una marca fina, educado, sereno y preciso. '
            'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'remallador': ('Sadachbia', 'Hombre limeño de 34 años, remallador a destajo, acelerado, picón y seguro de sí mismo. '
                   'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'rectista': ('Orus', 'Hombre limeño de 39 años, costurero de máquina recta, seco, orgulloso y de pocas palabras. '
                 'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'jornalero': ('Umbriel', 'Hombre limeño de 45 años, operario de taller, tranquilo, bromista y sin apuro. '
                  'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'jornalera': ('Sulafat', 'Mujer limeña de 38 años, operaria de taller, clara, cálida y firme. '
                  'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'aburrido': ('Enceladus', 'Joven limeño de 22 años, desganado, lento y con voz de sueño. '
                 'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'encargado': ('Alnilam', 'Hombre limeño de 44 años, encargado de taller, firme, apurado y mandón, pero buena gente. '
                  'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'patronista': ('Iapetus', 'Hombre limeño de 51 años, maestro patronista, sereno, claro y exacto. '
                   'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'practicante': ('Zubenelgenubi', 'Joven limeño de 20 años, practicante confiado y torpe, voz relajada y alegre. '
                    'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'tercerizador': ('Achird', 'Hombre limeño de 37 años, vendedor labioso, amigable y rápido. '
                     'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'auditor': ('Sadaltager', 'Hombre limeño de 46 años, auditor de calidad, formal, seco y educado. '
                'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'corte': ('Erinome', 'Mujer limeña de 48 años, maestra de corte de telas, voz baja, tensa y concentrada. '
              'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'mecanico': ('Rasalgethi', 'Hombre limeño de 58 años, mecánico de máquinas de coser, voz áspera, lenta y misteriosa. '
                 'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'taxista': ('es-419-podcaster-14', 'Hombre limeño de 48 años, taxista de Gamarra, voz seca, serena y de pocas palabras. '
                'Acento peruano de Lima, natural, conversando en la vida real, no locutor. '),
    'planchadora': ('Zephyr', 'Mujer limeña de 26 años, operaria de acabados, rápida, graciosa y quejosa. '
                    'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'ojalera': ('Laomedeia', 'Mujer limeña de 36 años, dueña de un servicio de ojal y botón, alegre, ágil y segura. '
                'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'bordadora': ('Vindemiatrix', 'Mujer limeña de 41 años, bordadora, dulce, paciente y detallista. '
                  'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'estampadora': ('Aoede', 'Mujer limeña de 29 años, estampadora, fresca, creativa y con chispa. '
                    'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'lavandera': ('Kore', 'Mujer limeña de 50 años, dueña de una lavandería, voz fuerte, firme y clara. '
                  'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'telera': ('Gacrux', 'Mujer limeña de 54 años, vendedora de telas, voz madura, cariñosa y vendedora. '
               'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'disenadora': ('Autonoe', 'Mujer limeña de 24 años, diseñadora de modas, emocionada, soñadora y dramática. '
                   'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
    'jaladora': ('Pulcherrima', 'Mujer limeña de 45 años, jaladora de Gamarra, voz potente, rápida y pregonera. '
                 'Acento peruano de Lima, natural, conversando en la vida real, no locutora. '),
}


# Voces de prueba (Microsoft Edge, gratis): solo cuando Gemini no da la suya. El video queda como borrador.
VOCES_PRUEBA = {'tio': 'es-PE-AlexNeural', 'rosa': 'es-PE-CamilaNeural', 'cliente': 'es-MX-DaliaNeural', 'maquinista': 'es-MX-JorgeNeural',
                'todista': 'es-CO-GonzaloNeural', 'habilitador': 'es-CL-LorenzoNeural', 'ronoso': 'es-AR-TomasNeural', 'vip': 'es-US-AlonsoNeural',
                'remallador': 'es-VE-SebastianNeural', 'rectista': 'es-BO-MarceloNeural', 'jornalero': 'es-EC-LuisNeural', 'jornalera': 'es-EC-AndreaNeural',
                'aburrido': 'es-HN-CarlosNeural', 'encargado': 'es-CR-JuanNeural', 'patronista': 'es-UY-MateoNeural', 'practicante': 'es-PR-VictorNeural',
                'tercerizador': 'es-DO-EmilioNeural', 'auditor': 'es-ES-AlvaroNeural', 'corte': 'es-PA-MargaritaNeural', 'mecanico': 'es-CU-ManuelNeural',
                'planchadora': 'es-CL-CatalinaNeural', 'ojalera': 'es-CR-MariaNeural', 'bordadora': 'es-CO-SalomeNeural', 'estampadora': 'es-VE-PaolaNeural',
                'lavandera': 'es-PY-TaniaNeural', 'telera': 'es-AR-ElenaNeural', 'disenadora': 'es-UY-ValentinaNeural', 'jaladora': 'es-DO-RamonaNeural',
                'taxista': 'es-PY-MarioNeural'}
CUPO = B / 'cupo_voces.json'


def pronunciar(texto):
    return texto.replace('www.chambatex.pe', 'chamba tex punto pe').replace('ChambaTex', 'Chamba, Tex')


GUIAS_VOZ = B / 'voces_guias'


def _publico(toma):
    return (toma.get('celular') or {}).get('guia')


def ruta_voz(toma, carpeta):
    if _publico(toma):  # una sola grabación por público, para todos los episodios
        return GUIAS_VOZ / f'{_publico(toma)}.wav'
    return (carpeta / toma['archivo']).resolve() if toma.get('archivo') else carpeta / 'voces' / f"{toma['id']}.wav"


def _sello(datos):
    return hashlib.sha256(json.dumps(datos, ensure_ascii=False).encode()).hexdigest()


def _huella(toma):
    return _sello([VOCES[toma['voz']], pronunciar(toma['texto']), toma.get('estilo', '')])


def ruta_prueba(toma, carpeta):
    """Aparte de las finales, para no confundirlas. El sello va en el nombre: si cambia el texto, es otro archivo."""
    return carpeta / 'salida' / 'voces_prueba' / f"{toma['id']}-{_sello([VOCES_PRUEBA[toma['voz']], pronunciar(toma['texto'])])[:12]}.wav"


def es_prueba(toma, carpeta):
    return falta(toma, carpeta) and ruta_prueba(toma, carpeta).exists()


def cupo_vuelve():
    """Hora (epoch) en que Gemini vuelve a dar voces; 0 si no avisó que se acabaron."""
    try:
        vuelve = json.loads(CUPO.read_text(encoding='utf-8'))['vuelve']
    except (OSError, ValueError, KeyError, TypeError):
        return 0
    return vuelve if vuelve > time.time() else 0


def _wav(pcm):
    salida = io.BytesIO()
    with wave.open(salida, 'wb') as wav:
        wav.setparams((1, 2, 24000, 0, 'NONE', ''))
        wav.writeframes(pcm)
    return salida.getvalue()


def _guardar(ruta, audio):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix('.tmp')
    temporal.write_bytes(audio)
    temporal.replace(ruta)


def _pedir_prueba(toma):
    try:
        import edge_tts

        async def leer():
            return b''.join([c['data'] async for c in edge_tts.Communicate(pronunciar(toma['texto']), VOCES_PRUEBA[toma['voz']]).stream()
                             if c['type'] == 'audio'])
        pcm = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'mp3', '-i', 'pipe:0', '-f', 's16le', '-ar', '24000', '-ac', '1', 'pipe:1'],
                             input=asyncio.run(leer()), stdout=subprocess.PIPE, check=True, timeout=60).stdout
        return (_wav(pcm), None) if pcm else (None, 'la voz de prueba llegó vacía')
    except Exception as error:  # sin internet, sin edge-tts o sin FFmpeg: se informa y no se pierde lo demás
        return None, f'la voz de prueba falló ({type(error).__name__})'


_tardanzas = []  # a la segunda espera agotada ya no se pregunta por las demás


def _sin_cupo(vuelve):
    return f"se acabaron las voces gratis de Gemini; vuelven a las {time.strftime('%H:%M', time.localtime(vuelve))}"


def _pedir(toma):
    if len(_tardanzas) > 1:
        return None, 'Gemini no contesta'
    if vuelve := cupo_vuelve():
        return None, _sin_cupo(vuelve)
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
            return (crudo if crudo[:4] == b'RIFF' else _wav(crudo)), None
        except urllib.error.HTTPError as error:
            fallo = f'Gemini respondió {error.code}'
            espera = int(error.headers.get('retry-after') or 0)
            if espera > 120:
                vuelve = time.time() + espera
                CUPO.write_text(json.dumps({'vuelve': vuelve}), encoding='utf-8')  # las demás ya ni preguntan
                fallo = _sin_cupo(vuelve)
            if espera > 120 or (error.code != 429 and error.code < 500):
                break
            if intento < 3:
                time.sleep(30 * (intento + 1))
        except (OSError, http.client.HTTPException, KeyError, IndexError, ValueError) as error:
            fallo = type(error).__name__
            if isinstance(getattr(error, 'reason', error), TimeoutError):
                fallo = 'Gemini no contesta'
                _tardanzas.append(toma['id'])
                if len(_tardanzas) > 1:
                    break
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


def _copia(toma, carpeta, huella):
    registro, clave = _registro(toma, carpeta)
    return registro.parent / 'anteriores' / f'{clave}-{huella[:12]}.wav'


def _poner(toma, carpeta, escribir):
    """Cambia la voz final y guarda la que había: cuesta cupo y al volver al guion anterior se necesita."""
    ruta, (registro, clave) = ruta_voz(toma, carpeta), _registro(toma, carpeta)
    vieja = _anotadas(registro).get(clave)
    if ruta.exists() and vieja:
        copia = _copia(toma, carpeta, vieja)
        copia.parent.mkdir(exist_ok=True)
        shutil.copy2(ruta, copia)
    escribir(ruta)
    _guardar(registro, json.dumps({**_anotadas(registro), clave: _huella(toma)}, indent=1).encode())


def _recuperar(toma, carpeta):
    copia = _copia(toma, carpeta, _huella(toma))
    if copia.exists():
        _poner(toma, carpeta, lambda ruta: shutil.copy2(copia, ruta))  # con su fecha: no cuenta como voz de hoy


def generar(ep, carpeta, rehacer=(), prueba=False):
    """Con prueba=True no se pide nada a Gemini: las que falten salen de prueba y no gastan cupo."""
    con_voz = [t for t in ep['tomas'] if t.get('voz') and not t.get('archivo')]
    desconocidas = set(rehacer) - {t['id'] for t in con_voz}
    if desconocidas:
        raise SystemExit(f'No hay voz que rehacer en: {", ".join(sorted(desconocidas))}.')
    for toma in con_voz:
        if toma['id'] not in rehacer and falta(toma, carpeta):
            _recuperar(toma, carpeta)
    faltan = [t for t in con_voz if t['id'] in rehacer or falta(t, carpeta)]
    fallos, sin_prueba = [], []
    if prueba:
        fallos, faltan = [(t, 'se guardan sus voces gratis para el video final') for t in faltan], []
    with ThreadPoolExecutor(2) as hilos:
        for toma, (audio, fallo) in zip(faltan, hilos.map(_pedir, faltan)):
            if fallo:
                fallos.append((toma, fallo))
                continue
            _poner(toma, carpeta, lambda ruta: _guardar(ruta, audio))
        print(f'Voces: {sum(not falta(t, carpeta) for t in faltan)} nuevas, {sum(not falta(t, carpeta) for t in con_voz)} finales en total.')
        sin_final = [t for t, _ in fallos if falta(t, carpeta)]
        pedir = [t for t in sin_final if not es_prueba(t, carpeta)]
        for toma, (audio, fallo) in zip(pedir, hilos.map(_pedir_prueba, pedir)):
            if fallo:
                sin_prueba.append(fallo)
            else:
                _guardar(ruta_prueba(toma, carpeta), audio)
    if fallos:
        print('Voces de Gemini: ' + '; '.join(dict.fromkeys(f for _, f in fallos)) + '.')
    if sin_prueba:
        raise SystemExit(f"No se pudieron hacer {len(sin_prueba)} voces de prueba: {'; '.join(dict.fromkeys(sin_prueba))}. "
                         'Revisa tu internet y vuelve a intentar. Tu guion sigue guardado.')
    if sin_final:
        print(f'{len(sin_final)} van con voz de prueba: el video queda como borrador.')
    if len(sin_final) < len(fallos):
        raise SystemExit('Se conservan las voces que ya tenías; no se pudieron rehacer.')
