"""Del tema al video del Tío ChambaTex. Uso: python tio.py todo "la tendencia de hoy"."""

import argparse
import json
from pathlib import Path
import re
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


def nuevo(tema, contexto, investigar, opciones=None):
    numeros = [int(m[1]) for c in EPISODIOS.glob('ep*') if (m := re.match(r'ep(\d+)', c.name))]
    numero = max(numeros + [2]) + 1  # los episodios 1 y 2 están en historico/
    simple = unicodedata.normalize('NFKD', tema).encode('ascii', 'ignore').decode().lower()
    carpeta = EPISODIOS / f"ep{numero:02d}-{re.sub(r'[^a-z0-9]+', '-', simple).strip('-')[:40].strip('-') or 'tema'}"
    texto = Path(contexto).read_text(encoding='utf-8') if contexto else ''
    if investigar:
        texto = f'{texto}\n{guion.investigar(tema)}'.strip()
    try:
        ep, errores = guion.crear(tema, numero, carpeta, texto, opciones)
    except (OSError, KeyError, IndexError) as error:
        motivo = {429: 'se acabó el cupo de Gemini por ahora', 503: 'Gemini está saturado'}.get(getattr(error, 'code', 0), type(error).__name__)
        raise SystemExit(f'No se pudo escribir el guion: {motivo}. Prueba de nuevo en unos minutos; no se guardó nada.')
    carpeta.mkdir(parents=True)
    (carpeta / 'episodio.json').write_text(json.dumps(ep, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'Guion: {carpeta / "episodio.json"}')
    if errores:
        raise SystemExit('Quedó como borrador; corrige esto:\n- ' + '\n- '.join(errores))
    return carpeta


def _varios(opciones):
    def leer(texto):
        valores = [x.strip() for x in texto.split(',') if x.strip()]
        malos = [x for x in valores if x not in opciones]
        if malos:
            raise argparse.ArgumentTypeError(f'no existe {", ".join(malos)}; hay: {", ".join(opciones)}')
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
        o.add_argument('--personajes', type=_varios(guion.QUIENES), help='separados por coma')
        o.add_argument('--humor', choices=list(guion.CATALOGO['humores']))
        o.add_argument('--estilo', choices=list(guion.CATALOGO['guias_estilo']), help='cómo se ve la guía')
        o.add_argument('--prompt', help='tus indicaciones para la historia')
    for orden, ayuda in [('revisar', 'comprueba el guion'), ('voces', 'genera las voces'),
                         ('muestras', 'una imagen por toma'), ('video', 'graba el MP4')]:
        o = ordenes.add_parser(orden, help=ayuda)
        o.add_argument('episodio', help='3, ep03 o el nombre de la carpeta')
        if orden == 'voces':
            o.add_argument('--rehacer', default='', help='ids separados por coma')
        if orden == 'video':
            o.add_argument('--reemplazar', action='store_true')
            o.add_argument('--procesos', type=int, default=2, choices=range(1, 5))
    o = ordenes.add_parser('panel', help='abre la página para elegir todo y escribir tu prompt')
    o.add_argument('--sin-abrir', action='store_true', help='no abre el navegador')
    a = p.parse_args()
    if a.orden == 'panel':
        import panel
        return panel.abrir(not a.sin_abrir)

    if a.orden in ('nuevo', 'todo'):
        carpeta = nuevo(a.tema, a.contexto, not a.sin_investigar,
                        {k: getattr(a, k) for k in ('publico', 'lugares', 'personajes', 'humor', 'estilo', 'prompt')})
    else:
        carpeta = buscar(a.episodio)
    ep = abrir(carpeta)
    if a.orden == 'revisar':
        print('Guion correcto: todo lo que se dice se ve.')
    if a.orden in ('voces', 'todo'):
        import voces
        voces.generar(ep, carpeta, [x.strip() for x in getattr(a, 'rehacer', '').split(',') if x.strip()])
    if a.orden in ('muestras', 'video', 'todo'):
        import montaje
        import video
        try:
            datos = montaje.preparar(ep, carpeta, ensayo=a.orden == 'muestras')
        except FileNotFoundError as error:
            raise SystemExit(f'Falta un archivo: {error}. Si es una voz, corre primero: python tio.py voces {ep["numero"]}')
        if a.orden == 'video':
            print(f'Video: {video.grabar(datos, carpeta, a.reemplazar, a.procesos)}')
        else:
            print(f'Muestras: {video.muestras(datos, carpeta)}\nSi te gustan: python tio.py video {ep["numero"]}')


if __name__ == '__main__':
    main()
