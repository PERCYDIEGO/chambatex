"""Captura la composición local con Chromium y la codifica con FFmpeg."""

import argparse
import json
from pathlib import Path
import subprocess

from playwright.sync_api import sync_playwright


FUENTE = Path(__file__).resolve().parent
DESTINO = FUENTE.parent / 'tio_chambatex_ep2.mp4'


def datos_montaje():
    contenido = (FUENTE / 'tiempos.js').read_text(encoding='utf-8')
    return json.loads(contenido.removeprefix('const MONTAJE = ').strip().removesuffix(';'))


def muestras(pagina, datos, salida, errores):
    salida.mkdir(parents=True, exist_ok=True)
    t = datos['motivos']
    puntos = {
        '01-crisis': 2.14, '02-pedido': 5.65, '03-entrada': 9.95,
        '04-mano-maquina': t['clac'] - .23, '05-remate': t['remate'] if 'remate' in t else t['clac'] + 1.0,
        '06-busca-bolsillo': t['agarre'] - .13, '07-toma-celular': t['agarre'] + .11,
        '08-sostiene-celular': t['celular'] - .10, '09-busqueda': t['ficha'] + .58,
        '10-respuesta': t['mensaje'] + .85, '11-regreso': t['regreso'] + .82,
        '12-cierre': t['outro'] + 2.01, '13-foto': t['pista'] + 1.46,
    }
    cuadro = pagina.locator('#episodio')
    dimensiones = pagina.evaluate('''() => ({
        ancho: document.documentElement.scrollWidth,
        alto: document.documentElement.scrollHeight,
        imágenes: [...document.images].map(i => [i.getAttribute('src'), i.complete && i.naturalWidth > 0])
    })''')
    for nombre, instante in puntos.items():
        pagina.evaluate('t => window.renderizar(t)', instante)
        cuadro.screenshot(path=str(salida / f'{nombre}.png'), timeout=20000)
    if dimensiones['ancho'] != 1080 or dimensiones['alto'] != 1920:
        raise RuntimeError(f'El lienzo desborda el tamaño de video: {dimensiones}')
    if not all(ok for _, ok in dimensiones['imágenes']):
        raise RuntimeError(f'Hay recursos sin cargar: {dimensiones}')
    informe = {'capturas': puntos, 'lienzo': dimensiones, 'errores': errores}
    (salida / 'qa.json').write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')


def codificar(pagina, datos, destino, errores):
    if destino.exists():
        raise FileExistsError(f'Ya existe {destino}')
    temporal = destino.with_suffix('.en-render.mp4')
    fps = datos['fps']
    cuadros = round(datos['motivos']['fin'] * fps)
    ffmpeg = [
        'ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
        '-f', 'image2pipe', '-framerate', str(fps), '-vcodec', 'mjpeg', '-threads', '1', '-i', 'pipe:0',
        '-i', str(FUENTE / 'mezcla.wav'), '-vf', 'format=yuv420p',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-threads', '2',
        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest',
        '-metadata', 'title=Tío ChambaTex · La recta se plantó',
        '-metadata', 'artist=Licares Solutions',
        '-metadata', 'comment=Música de la biblioteca de Percy: Sonido amazónico, Los Mirlos',
        str(temporal),
    ]
    with subprocess.Popen(ffmpeg, stdin=subprocess.PIPE) as proceso:
        try:
            for cuadro in range(cuadros):
                pagina.evaluate('t => window.renderizar(t)', cuadro / fps)
                if errores:
                    raise RuntimeError(errores[-1])
                imagen = pagina.screenshot(type='jpeg', quality=92, timeout=20000)
                proceso.stdin.write(imagen)
                if cuadro % 120 == 0:
                    print(f'Cuadro {cuadro}/{cuadros}', flush=True)
        finally:
            proceso.stdin.close()
        if proceso.wait() != 0:
            raise RuntimeError('FFmpeg no pudo guardar el video')
    temporal.rename(destino)
    print(destino, flush=True)


def main():
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument('--muestras', type=Path)
    argumentos.add_argument('--salida', type=Path, default=DESTINO)
    opciones = argumentos.parse_args()
    datos = datos_montaje()
    errores = []
    with sync_playwright() as playwright:
        navegador = playwright.chromium.launch(headless=True, args=['--disable-background-networking'])
        try:
            pagina = navegador.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
            pagina.on('pageerror', lambda error: errores.append(str(error)))
            pagina.route('http*/**', lambda peticion: peticion.abort())
            pagina.goto((FUENTE / 'index.html').as_uri(), wait_until='load')
            pagina.evaluate('document.fonts.ready.then(() => true)')
            if errores:
                raise RuntimeError(errores[-1])
            if opciones.muestras:
                muestras(pagina, datos, opciones.muestras, errores)
            else:
                codificar(pagina, datos, opciones.salida, errores)
            if errores:
                raise RuntimeError(errores[-1])
        finally:
            navegador.close()


if __name__ == '__main__':
    main()
