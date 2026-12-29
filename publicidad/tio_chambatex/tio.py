"""Del tema al video del Tío ChambaTex. Uso: python tio.py todo "la tendencia de hoy"."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import unicodedata

import guion

EPISODIOS = guion.B / 'episodios'
PRIMER_EPISODIO_EN_REVISION = 2


class ErrorDeSerie(ValueError):
    """El estado de revisión no permite esta acción."""


def buscar(nombre):
    numero = re.fullmatch(r'(?:ep)?0*(\d+)', nombre.lower())
    patron = f'ep{int(numero[1]):02d}-*' if numero else nombre
    halladas = [c for c in EPISODIOS.glob(patron) if (c / 'episodio.json').is_file()]
    if len(halladas) != 1:
        raise SystemExit(f'No encuentro un único episodio «{nombre}» (hay {len(halladas)}).')
    return halladas[0]


def abrir(carpeta):
    try:
        ep = json.loads((carpeta / 'episodio.json').read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise SystemExit(f'episodio.json no es JSON válido: línea {error.lineno}.')
    errores = guion.validar(ep, carpeta)
    if errores:
        raise SystemExit('El guion todavía no se puede producir:\n- ' + '\n- '.join(errores))
    return guion.completar(ep)


def siguiente():
    """El número que Percy tiene en revisión, aunque existan borradores posteriores."""
    try:
        estado = json.loads((EPISODIOS / '.revision.json').read_text(encoding='utf-8'))
        numero = estado['en_revision']
    except FileNotFoundError:
        return PRIMER_EPISODIO_EN_REVISION
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ErrorDeSerie('No se pudo leer el estado de revisión de la serie.') from error
    if type(numero) is not int or numero < PRIMER_EPISODIO_EN_REVISION:
        raise ErrorDeSerie('El número del episodio en revisión no es válido.')
    return numero


def _exigir_en_revision(numero):
    actual = siguiente()
    if numero > actual:
        raise ErrorDeSerie(f'El episodio {actual} sigue en revisión. Aprueba su video antes de trabajar en el episodio {numero}.')
    if numero < actual:
        raise ErrorDeSerie(f'El episodio {numero} ya fue aprobado. Ahora está en revisión el episodio {actual}.')


def _folio(carpeta):
    if datos := re.match(r'ep(\d+)-', carpeta.name):
        return int(datos[1])
    raise ErrorDeSerie(f'La carpeta «{carpeta.name}» no identifica el número del episodio.')


def aprobar(numero, archivo=None):
    """Registra una confirmación expresa sobre un video y habilita el siguiente número."""
    _exigir_en_revision(numero)
    if archivo:
        ruta = Path(archivo).resolve()
    else:
        carpeta = buscar(str(numero))
        ruta = carpeta / 'salida' / f'{carpeta.name}.mp4'
    if ruta.suffix.lower() != '.mp4' or not ruta.is_file() or ruta.stat().st_size == 0:
        raise ErrorDeSerie(f'Falta el MP4 del episodio {numero} que quieres aprobar.')
    if not archivo and ruta.stat().st_mtime_ns < (carpeta / 'episodio.json').stat().st_mtime_ns:
        raise ErrorDeSerie(f'El MP4 del episodio {numero} es anterior al guion actual. Revisa una versión actualizada.')
    estado = {'en_revision': numero + 1, 'aprobado': numero, 'video_aprobado': str(ruta)}
    EPISODIOS.mkdir(parents=True, exist_ok=True)
    destino = EPISODIOS / '.revision.json'
    temporal = destino.with_suffix('.tmp')
    temporal.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    temporal.replace(destino)
    print(f'Episodio {numero} aprobado. Ahora está en revisión el episodio {numero + 1}.')


def en_revision():
    """La carpeta del episodio que Percy está revisando, o None si aún no tiene guion."""
    return next((c for c in sorted(EPISODIOS.glob(f'ep{siguiente():02d}-*')) if (c / 'episodio.json').is_file()), None)


def nuevo(tema, contexto, investigar, opciones=None):
    """Guion con lo elegido. Si el episodio en revisión ya tiene uno, este es su versión nueva y el otro queda en anterior-NNN.json."""
    numero, carpeta = siguiente(), en_revision()
    if carpeta and (carpeta / 'salida' / f'{carpeta.name}.mp4').exists():
        raise ErrorDeSerie(f'El episodio {numero} ya tiene su video final. Apruébalo para empezar el {numero + 1}: python tio.py aprobar {numero}')
    hay = carpeta is not None
    simple = unicodedata.normalize('NFKD', tema).encode('ascii', 'ignore').decode().lower()
    carpeta = carpeta or EPISODIOS / f"ep{numero:02d}-{re.sub(r'[^a-z0-9]+', '-', simple).strip('-')[:40].strip('-') or 'tema'}"
    texto = Path(contexto).read_text(encoding='utf-8') if contexto else ''
    guion.MODO = (opciones or {}).get('modo')
    if investigar and guion.MODO not in ('prueba', 'codex'):  # el buscador es de Gemini
        texto = f'{texto}\n{guion.investigar(tema)}'.strip()
    try:
        ep, errores = guion.crear(tema, numero, carpeta, texto, opciones)
        ep['opciones'] = {**{k: v for k, v in (opciones or {}).items() if v}, 'contexto': texto}
    except (OSError, KeyError, IndexError) as error:
        raise SystemExit(_motivo(error))
    if hay:
        return _reemplazar(ep, errores, carpeta)
    carpeta.mkdir(parents=True)
    return _guardar(ep, errores, carpeta)


def _motivo(error):
    if guion.MODO == 'prueba':
        return 'No se pudo escribir el guion de prueba: la IA gratis de esta PC (Hermes) no contestó. Revisa que Hermes esté abierto o genera el guion real.'
    if guion.MODO == 'codex':
        if 'sin cupo' in str(error):
            return 'No se pudo escribir el guion: la cuenta de Codex se quedó sin cupo. Recárgala o espera a que se renueve; mientras tanto genera el guion de prueba, que es gratis. Lo que elegiste sigue marcado.'
        que = 'tardó demasiado' if isinstance(error, TimeoutError) else 'no contestó'
        return f'No se pudo escribir el guion: Codex {que}. Revisa que siga con tu cuenta abierta y con cupo, o genera el guion de prueba o el real; lo que elegiste sigue marcado.'
    motivo = 'Gemini tardó demasiado en responder' if isinstance(error, TimeoutError) else {429: 'se acabó el cupo de Gemini por ahora', 503: 'Gemini está saturado'}.get(getattr(error, 'code', 0), type(error).__name__)
    return (f'No se pudo escribir el guion: {motivo}. Prueba de nuevo en unos minutos o genera un guion de prueba, que es gratis; lo que elegiste sigue marcado.')


def _guardar(ep, errores, carpeta):
    paso = carpeta / 'episodio.tmp'
    paso.write_text(json.dumps(ep, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    paso.replace(carpeta / 'episodio.json')
    print(f'Guion: {carpeta / "episodio.json"}')
    if errores:
        raise SystemExit('El guion salió con errores y no se puede grabar. Escríbelo de nuevo con «Otro guion» (python tio.py otro N):\n- ' + '\n- '.join(errores))
    return carpeta


def _reemplazar(ep, errores, carpeta):
    if errores:
        raise SystemExit('La historia nueva no salió bien; se conserva la que tenías. Prueba otra vez.\n- ' + '\n- '.join(errores))
    viejos = anteriores(carpeta)
    shutil.copyfile(carpeta / 'episodio.json', carpeta / f'anterior-{_numero(viejos[-1]) + 1 if viejos else 500}.json')
    return _guardar(ep, errores, carpeta)


def anteriores(carpeta):
    return sorted(carpeta.glob('anterior-*.json'))


def _numero(ruta):
    return int(ruta.stem.split('-')[1])


def otro(carpeta):
    """Otra historia con el mismo tema y opciones. La actual queda en anterior-NNN.json por si era mejor."""
    actual = json.loads((carpeta / 'episodio.json').read_text(encoding='utf-8'))
    guia = next((t['celular'] for t in actual['tomas'] if t.get('escena') == 'celular'), {})
    opciones = actual.get('opciones') or {'publico': guia.get('guia'), 'estilo': guia.get('estilo'), 'musica': actual['musica']['busca']}
    version = f"{actual['titulo']}: {' '.join(map(str, actual['gancho']))}"
    guion.MODO = opciones.get('modo')
    opciones = {**opciones, 'evita': [*opciones.get('evita', []), version][-6:]}
    try:
        ep, errores = guion.crear(actual['tema'], actual['numero'], carpeta, opciones.get('contexto', ''), opciones)
    except (OSError, KeyError, IndexError) as error:
        raise SystemExit(_motivo(error))
    ep['opciones'] = opciones
    _reemplazar(ep, errores, carpeta)


def volver(carpeta):
    """Recupera el guion anterior; repetido, recorre todas las versiones y ninguna se pierde."""
    viejos = anteriores(carpeta)
    if not viejos:
        raise SystemExit('No hay un guion anterior.')
    shutil.copyfile(carpeta / 'episodio.json', carpeta / f'anterior-{_numero(viejos[0]) - 1}.json')
    viejos[-1].replace(carpeta / 'episodio.json')


def _bloquear():
    """Un solo trabajo a la vez, sea del panel o de la consola. Windows suelta el bloqueo si el programa se cae."""
    archivo = open(guion.B / '.bloqueo', 'a+b')
    if os.name == 'nt':
        import msvcrt
        archivo.seek(0)
        try:
            msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            archivo.close()
            raise SystemExit('Ya hay otro trabajo del Tío en marcha (panel o consola). Espera a que termine y vuelve a intentar.')
    return archivo


def _varios(opciones, tope=99):
    def leer(texto):
        valores = [x.strip() for x in texto.split(',') if x.strip()]
        malos = [x for x in valores if x not in opciones]
        if malos:
            raise argparse.ArgumentTypeError(f'no existe {", ".join(malos)}; hay: {", ".join(opciones)}')
        if len(set(valores)) > tope:
            raise argparse.ArgumentTypeError(f'elige hasta {tope}')
        return valores
    return leer


def main():
    for salida in filter(None, (sys.stdout, sys.stderr)):  # con pythonw no hay consola
        salida.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__)
    ordenes = p.add_subparsers(dest='orden', required=True)
    for orden, ayuda in [('nuevo', 'escribe el guion desde un tema'), ('todo', 'guion, voces y muestras')]:
        o = ordenes.add_parser(orden, help=ayuda)
        o.add_argument('tema')
        o.add_argument('--contexto', help='archivo de texto con datos del tema')
        o.add_argument('--sin-investigar', action='store_true')
        o.add_argument('--publico', choices=list(guion.GUIAS), default='clientes', help='a quién se guía en el celular')
        o.add_argument('--lugares', type=_varios(guion.CATALOGO['lugares']), help='separados por coma')
        o.add_argument('--personajes', type=_varios(guion.QUIENES, guion.MAX_PERSONAJES), help='separados por coma, hasta 4')
        o.add_argument('--humor', choices=list(guion.CATALOGO['humores']))
        o.add_argument('--estilo', choices=list(guion.CATALOGO['guias_estilo']), help='cómo se ve la guía')
        o.add_argument('--equipo', choices=list(guion.CATALOGO['guias_equipo']), help='dónde se enseñan los pasos: celular o computadora')
        o.add_argument('--largo', choices=list(guion.CATALOGO['duraciones']), default='larga', help='larga: unos 70 s; corta: unos 45 s')
        o.add_argument('--musica', choices=[c['busca'] for c in guion.MUSICA['canciones']], help='si falta, la elige el guion')
        o.add_argument('--modo', choices=['prueba', 'real', 'codex'], help='prueba: IA local gratis; real: solo Gemini; codex: tu cuenta de ChatGPT. Si falta: Gemini y, si falla, la local')
        o.add_argument('--prompt', help='tus indicaciones para la historia')
        o.add_argument('--ajuste', help='reemplaza el texto que sale de lo elegido (lo escribe el panel)')
    for orden, ayuda in [('revisar', 'comprueba el guion'), ('voces', 'genera las voces'),
                         ('muestras', 'una imagen por toma'), ('video', 'graba el MP4'), ('producir', 'voces que falten y MP4, de corrido'),
                         ('otro', 'escribe otra historia con el mismo tema y opciones'), ('volver', 'recupera el guion anterior')]:
        o = ordenes.add_parser(orden, help=ayuda)
        o.add_argument('episodio', help='3, ep03 o el nombre de la carpeta')
        if orden == 'voces':
            o.add_argument('--rehacer', default='', help='ids separados por coma')
        if orden in ('video', 'producir'):
            o.add_argument('--reemplazar', action='store_true')
            if orden == 'producir':
                o.add_argument('--prueba', action='store_true', help='borrador: no gasta voces de Gemini')
            o.add_argument('--procesos', type=int, default=2, choices=range(1, 5))
    o = ordenes.add_parser('panel', help='abre la página para elegir todo y escribir tu prompt')
    o.add_argument('--sin-abrir', action='store_true', help='no abre el navegador')
    o = ordenes.add_parser('aprobar', help='confirma el video del episodio en revisión y habilita el siguiente')
    o.add_argument('episodio', type=int)
    o.add_argument('--video', help='MP4 revisado, si el video está fuera de la salida del episodio')
    a = p.parse_args()
    if a.orden == 'panel':
        import panel
        return panel.abrir(not a.sin_abrir)
    bloqueo = None if a.orden == 'revisar' else _bloquear()  # se suelta al terminar el programa

    if a.orden == 'aprobar':
        return aprobar(a.episodio, a.video)
    if a.orden in ('nuevo', 'todo'):
        carpeta = nuevo(a.tema, a.contexto, not a.sin_investigar,
                        {k: getattr(a, k) for k in ('publico', 'lugares', 'personajes', 'humor', 'estilo', 'equipo', 'largo', 'musica', 'prompt', 'ajuste', 'modo')})
    else:
        carpeta = buscar(a.episodio)
        if a.orden != 'revisar':
            _exigir_en_revision(_folio(carpeta))
    if a.orden in ('otro', 'volver'):
        {'otro': otro, 'volver': volver}[a.orden](carpeta)
    if a.orden in ('nuevo', 'todo', 'otro', 'volver'):
        import video
        for viejo in (carpeta / 'salida' / 'muestras' / 'hoja.jpg', video.ruta_borrador(carpeta)):
            viejo.unlink(missing_ok=True)  # eran de la otra historia
    ep = abrir(carpeta)
    if a.orden == 'revisar':
        print('Guion correcto: todo lo que se dice se ve.')
    if a.orden in ('voces', 'todo', 'producir'):
        import voces
        voces.generar(ep, carpeta, [x.strip() for x in getattr(a, 'rehacer', '').split(',') if x.strip()], getattr(a, 'prueba', False) or getattr(a, 'modo', None) == 'prueba')
    if a.orden in ('muestras', 'video', 'todo', 'producir'):
        import montaje
        import video
        try:
            datos = montaje.preparar(ep, carpeta, ensayo=a.orden == 'muestras')
        except FileNotFoundError as error:
            raise SystemExit(f'Falta un archivo: {error}. Si es una voz, corre primero: python tio.py voces {ep["numero"]}')
        if a.orden in ('video', 'producir'):
            print(f'Video: {video.grabar(datos, carpeta, a.reemplazar, a.procesos)}')
        else:
            print(f'Muestras: {video.muestras(datos, carpeta)}\nSi te gustan: python tio.py video {ep["numero"]}')


if __name__ == '__main__':
    try:
        main()
    except ErrorDeSerie as error:
        raise SystemExit(str(error)) from None
