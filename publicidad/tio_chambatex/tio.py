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
    numeros = [int(m[1]) for c in EPISODIOS.glob('ep*') if (m := re.match(r'ep(\d+)', c.name))]
    return max(numeros + [2]) + 1  # los episodios 1 y 2 están en historico/


def nuevo(tema, contexto, investigar, opciones=None):
    numero = siguiente()
    simple = unicodedata.normalize('NFKD', tema).encode('ascii', 'ignore').decode().lower()
    carpeta = EPISODIOS / f"ep{numero:02d}-{re.sub(r'[^a-z0-9]+', '-', simple).strip('-')[:40].strip('-') or 'tema'}"
    texto = Path(contexto).read_text(encoding='utf-8') if contexto else ''
    guion.MODO = (opciones or {}).get('modo')
    if investigar and guion.MODO not in ('prueba', 'codex'):  # el buscador es de Gemini
        texto = f'{texto}\n{guion.investigar(tema)}'.strip()
    try:
        ep, errores = guion.crear(tema, numero, carpeta, texto, opciones)
        ep['opciones'] = {**{k: v for k, v in (opciones or {}).items() if v}, 'contexto': texto}
    except (OSError, KeyError, IndexError) as error:
        raise SystemExit(_motivo(error))
    carpeta.mkdir(parents=True)
    return _guardar(ep, errores, carpeta)


def _motivo(error):
    if guion.MODO == 'prueba':
        return 'No se pudo escribir el guion de prueba: la IA gratis de esta PC (Hermes) no contestó. Revisa que Hermes esté abierto o genera el guion real.'
    if guion.MODO == 'codex':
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
    if errores:
        raise SystemExit('La historia nueva no salió bien; se conserva la que tenías. Prueba otra vez.\n- ' + '\n- '.join(errores))
    ep['opciones'] = opciones
    viejos = anteriores(carpeta)
    shutil.copyfile(carpeta / 'episodio.json', carpeta / f'anterior-{_numero(viejos[-1]) + 1 if viejos else 500}.json')
    _guardar(ep, errores, carpeta)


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
    a = p.parse_args()
    if a.orden == 'panel':
        import panel
        return panel.abrir(not a.sin_abrir)
    bloqueo = None if a.orden == 'revisar' else _bloquear()  # se suelta al terminar el programa

    if a.orden in ('nuevo', 'todo'):
        carpeta = nuevo(a.tema, a.contexto, not a.sin_investigar,
                        {k: getattr(a, k) for k in ('publico', 'lugares', 'personajes', 'humor', 'estilo', 'musica', 'prompt', 'ajuste', 'modo')})
    else:
        carpeta = buscar(a.episodio)
    if a.orden in ('otro', 'volver'):
        {'otro': otro, 'volver': volver}[a.orden](carpeta)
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
    main()
