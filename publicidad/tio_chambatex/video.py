"""Dibuja los cuadros con Chromium oculto y los codifica con FFmpeg."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import time

from playwright.sync_api import sync_playwright

B = Path(__file__).resolve().parent
# Va dentro de la imagen: así un borrador reenviado por error se reconoce.
MARCA = '''body::after{content:"BORRADOR · voces de prueba";position:fixed;z-index:99999;top:24px;left:50%;transform:translateX(-50%);
white-space:nowrap;background:#f0b24a;color:#161b3a;font:700 38px/1 Instrument,sans-serif;padding:16px 30px;border-radius:40px}'''


@contextmanager
def lienzo(datos):
    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True, args=['--disable-gpu'])
        try:
            pagina = navegador.new_page(viewport={'width': 1080, 'height': 1920})
            errores = []
            pagina.on('pageerror', lambda e: errores.append(str(e)))
            pagina.route('http*://**', lambda ruta: ruta.abort())
            pagina.add_init_script('window.MONTAJE = ' + json.dumps(datos, ensure_ascii=False))
            pagina.goto((B / 'motor' / 'index.html').as_uri())
            try:
                pagina.wait_for_function('window.listo === true', timeout=120000)
            except Exception as error:
                raise RuntimeError(errores[0] if errores else 'El motor no terminó de cargar.') from error

            def dibujar(t):
                pagina.evaluate('t => window.renderizar(t)', t)
                if errores:
                    raise RuntimeError(f'Error al dibujar el segundo {t:.2f}: {errores[-1]}')
            yield pagina, dibujar
        finally:
            navegador.close()


def muestras(datos, carpeta):
    destino = carpeta / 'salida' / 'muestras'
    destino.mkdir(parents=True, exist_ok=True)
    for vieja in destino.glob('*.png'):
        vieja.unlink()
    with lienzo(datos) as (pagina, dibujar):
        medida = pagina.evaluate('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]')
        if medida != [1080, 1920]:
            raise RuntimeError(f'El lienzo mide {medida} y debe medir 1080×1920.')
        for i, toma in enumerate(datos['tomas'], 1):
            habla = toma['voz_fin'] > toma['voz_inicio']
            momentos = [(toma['voz_inicio'] + toma['voz_fin']) / 2 if habla else (toma['inicio'] + toma['fin']) / 2]
            if toma.get('pasos'):  # cada paso justo cuando el dedo toca; el chat, ya respondido
                momentos = [p['inicio'] - .42 for p in toma['pasos'][1:]] + [toma['fin'] - .3]
            for j, momento in enumerate(momentos, 1):
                dibujar(momento)
                pagina.screenshot(path=str(destino / f"{i:02d}-{toma['id']}{j if len(momentos) > 1 else ''}.png"), timeout=60000)
    # Entrada con concat para no depender de comodines, que FFmpeg no trae en Windows.
    lista = destino / 'lista.txt'
    lista.write_text(''.join(f"file '{p.name}'\n" for p in sorted(destino.glob('*.png'))), encoding='utf-8')
    filas = -(-len(list(destino.glob('*.png'))) // 4)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-i', str(lista), '-vf',
                    f'scale=360:-2,tile=4x{filas}:padding=8', '-frames:v', '1', '-q:v', '3', str(destino / 'hoja.jpg')], check=True)
    lista.unlink()
    return destino / 'hoja.jpg'


def _tramo(datos, desde, hasta, destino):
    fps = datos['fps']
    with subprocess.Popen([
        'ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(fps), '-vcodec', 'mjpeg', '-i', 'pipe:0',
        '-vf', 'format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-threads', '2', str(destino),
    ], stdin=subprocess.PIPE) as ffmpeg:
        try:
            with lienzo(datos) as (pagina, dibujar):
                if datos.get('borrador'):
                    pagina.add_style_tag(content=MARCA)
                for cuadro in range(desde, hasta):
                    dibujar(cuadro / fps)
                    ffmpeg.stdin.write(pagina.screenshot(type='jpeg', quality=94, timeout=60000))
            ffmpeg.stdin.close()
            if ffmpeg.wait():
                raise RuntimeError('FFmpeg no pudo codificar un tramo.')
        except BaseException:
            ffmpeg.kill()
            raise


def ruta_borrador(carpeta):
    return carpeta / 'salida' / f'{carpeta.name}-borrador.mp4'


def _colocar(temporal, destino):
    """Windows no deja reemplazar un video abierto: se insiste un rato y, si no, se guarda al lado."""
    for _ in range(10):
        try:
            return temporal.replace(destino)
        except PermissionError:
            time.sleep(1)
    aparte = destino.with_name(f'{destino.stem}-nuevo.mp4')
    print(f'El video anterior está abierto; el nuevo quedó como {aparte.name}.')
    return temporal.replace(aparte)


def grabar(datos, carpeta, reemplazar=False, procesos=2):
    salida = carpeta / 'salida'
    borrador = datos.get('borrador')
    destino = ruta_borrador(carpeta) if borrador else salida / f'{carpeta.name}.mp4'
    temporal, lista = salida / 'en-render.mp4', salida / 'tramos.txt'
    if not borrador and destino.exists() and not reemplazar:
        raise SystemExit(f'Ya existe {destino}. Usa --reemplazar para grabarlo de nuevo.')
    cuadros = round(datos['fin'] * datos['fps'])
    cortes = [cuadros * i // procesos for i in range(procesos + 1)]
    tramos = [salida / f'tramo{i}.mp4' for i in range(procesos)]
    ep = datos['episodio']
    try:
        with ProcessPoolExecutor(procesos) as grupo:
            for tarea in [grupo.submit(_tramo, datos, a, b, t) for a, b, t in zip(cortes, cortes[1:], tramos)]:
                tarea.result()
        lista.write_text(''.join(f"file '{t.name}'\n" for t in tramos), encoding='utf-8')
        subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-i', str(lista), '-i', str(salida / 'mezcla.wav'),
            '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
            '-metadata', f"title={'BORRADOR · ' if borrador else ''}Tío ChambaTex · {ep['titulo']}", '-metadata', 'artist=Licares Solutions',
            '-metadata', f"comment=Música: {ep['musica']['busca']}", str(temporal)], check=True)
        destino = _colocar(temporal, destino)
        if not borrador and destino.name == f'{carpeta.name}.mp4':
            ruta_borrador(carpeta).unlink(missing_ok=True)  # ya lo reemplaza el final
    finally:
        for resto in [*tramos, lista, temporal]:
            resto.unlink(missing_ok=True)
    return destino
