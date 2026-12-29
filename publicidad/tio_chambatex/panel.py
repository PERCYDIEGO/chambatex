"""Panel local del Tío ChambaTex: elegir escenario, personajes, tema y prompt, y producir sin comandos."""
import functools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit
import urllib.request
import webbrowser

import guion
import montaje
import publicar
import tio
import video
import voces

PUERTO = 8097
CUPO_DIARIO = 10
URL = f'http://127.0.0.1:{PUERTO}'
ESTATICOS = guion.B.parents[1] / 'static' / 'vendor'
NOMBRES = {'lugares': {'taller': 'Taller', 'gamarra': 'Calle de Gamarra', 'galeria': 'Galería', 'cliente': 'Local del cliente', 'lluvia': 'Calle inundada', 'taxi': 'Taxi en Gamarra'},
           'humores': {'renegon': 'Renegón', 'enredo': 'Enredo', 'picaro': 'Pícaro', 'tierno': 'Tierno', 'exagerado': 'Exagerado'},
           'guias_estilo': {'tio': 'El Tío señala', 'grande': 'Pantalla grande', 'lista': 'Lista de pasos'},
           'guias_equipo': {'celular': 'Celular', 'pc': 'Computadora'},
           'duraciones': {'larga': 'Larga, unos 70 s', 'corta': 'Corta, unos 45 s'}}
NOMBRES_MUSICA = {'El Pelejito Bailarin': 'El Pelejito Bailarín', 'Sonido Amazonico': 'Sonido Amazónico', 'Carinito': 'Cariñito', 'Sacalo Sacalo': 'Sácalo, Sácalo'}
candado = threading.Lock()
trabajo = {'ocupado': False, 'nombre': '', 'salida': '', 'ok': None, 'desde': 0, 'episodio': '', 'accion': '', 'redes': {}}


def _modo(d, *otros):
    if d.get('modo') not in ('prueba', 'real', *otros):
        raise ValueError('Elige si es de prueba o real.')
    return d['modo']


def orden(d):
    """De lo elegido en la página a los argumentos de tio.py; tio.py vuelve a validar cada valor."""
    accion = d.get('accion')
    if accion in ('muestras', 'producir', 'otro', 'volver'):
        carpeta = d.get('episodio')
        if carpeta not in [c.name for c in tio.EPISODIOS.glob('ep*')]:
            raise ValueError('Ese episodio no existe.')
        if accion in ('otro', 'volver') and _archivos(tio.EPISODIOS / carpeta)['video'].exists():
            raise ValueError('Ese episodio ya tiene su video final y su guion no se cambia.')
        extra = []
        if accion == 'producir':
            modo, libres = _modo(d), voces_libres()
            try:
                faltan = _faltan(tio.abrir(tio.EPISODIOS / carpeta), tio.EPISODIOS / carpeta)
            except SystemExit:
                faltan = 0  # guion con errores: tio.py los explica
            # Si hoy no alcanza, no se gasta cupo a medias. Con el cupo entero sí: hay guiones de más de 10 voces.
            if modo == 'real' and CUPO_DIARIO > libres < faltan:
                raise ValueError(f'Para el video real faltan {faltan} voces originales y hoy quedan unas {libres}. Vuelven a las {vuelven()} Mientras tanto, haz el video de prueba.')
            extra = ['--reemplazar'] + (['--prueba'] if modo == 'prueba' else [])
        return [accion, *extra, '--', carpeta]
    if accion != 'nuevo':
        raise ValueError('Acción desconocida.')
    tema, prompt = (' '.join(str(d.get(k) or '').split()) for k in ('tema', 'prompt'))
    if not 4 <= len(tema) <= 140:
        raise ValueError('Escribe el tema (de 4 a 140 letras).')
    if len(prompt) > 1500:
        raise ValueError('El prompt pasa de 1500 letras.')
    ajuste = str(d.get('ajuste') or '').strip()
    if len(ajuste) > guion.MAX_AJUSTE:
        raise ValueError(f'Lo que ajustaste en el prompt pasa de {guion.MAX_AJUSTE} letras.')
    args = ['nuevo', f'--modo={_modo(d, "codex")}'] + ([] if d.get('investigar') else ['--sin-investigar'])
    for campo in ('lugares', 'personajes'):
        if d.get(campo):
            args.append(f'--{campo}=' + ','.join(map(str, d[campo])))
    for campo in ('publico', 'humor', 'estilo', 'equipo', 'largo', 'musica'):
        if d.get(campo):
            args.append(f'--{campo}={d[campo]}')
    return args + ([f'--prompt={prompt}'] if prompt else []) + ([f'--ajuste={ajuste}'] if ajuste else []) + ['--', tema]


def ver_prompt(d):
    """Lo que leerá la IA con lo marcado ahora en la página. No llama a ninguna IA."""
    elegido = {'publico': 'clientes', **{k: d[k] for k in ('publico', 'lugares', 'personajes', 'humor', 'estilo', 'equipo', 'largo', 'musica') if d.get(k)}}
    elegido['prompt'] = ' '.join(str(d.get('prompt') or '').split())
    numero, tema = tio.siguiente(), ' '.join(str(d.get('tema') or '').split()) or '(falta escribir el tema)'
    receta = {k: ' '.join(str((d.get('pasos') or {}).get(k) or '').split()) or p['texto'] for k, p in guion.PASOS.items()}
    contexto = '(en el guion real va aquí lo que se encuentre en internet sobre el tema)' if d.get('investigar') else ''
    try:
        return {'pedido': guion._pedido(elegido),
                'completo': guion.armar(tema, numero, tio.EPISODIOS / f'ep{numero:02d}-', contexto, {**elegido, 'ajuste': str(d.get('ajuste') or '').strip()},
                                        guion.personajes(), str(d.get('consideraciones') or '').strip(), receta)}
    except (LookupError, StopIteration, AttributeError):
        raise ValueError('Hay una opción que no existe. Recarga la página.')


def inventar(d):
    tema, titular, evita = (' '.join(str(d.get(k) or '').split()) for k in ('tema', 'titular', 'evita'))
    if not 4 <= len(tema) <= 140:
        raise ValueError('Primero escribe el tema o elige uno.')
    if d.get('publico') not in guion.GUIAS:
        raise ValueError('Elige a quién quieres captar.')
    elenco, lugares = ([k for k in validos if k in (d.get(c) or [])] for c, validos in (('personajes', guion.QUIENES), ('lugares', guion.CATALOGO['lugares'])))
    return guion.idea(tema, d['publico'], titular[:220], evita[:1500], elenco, lugares)


def _correr(args):
    python = Path(sys.executable).with_name('python.exe' if os.name == 'nt' else Path(sys.executable).name)
    proceso = subprocess.Popen([str(python), '-u', 'tio.py', *args], cwd=guion.B, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    for linea in proceso.stdout:
        trabajo['salida'] = (trabajo['salida'] + linea)[-6000:]
    return proceso.wait() == 0


def _trabajar(args):
    ok = False
    try:
        ok = _correr(args)
        if args[0] == 'nuevo':
            carpeta = tio.en_revision()
            trabajo['episodio'] = carpeta.name if carpeta else ''
        if ok and args[0] in ('nuevo', 'otro', 'volver'):
            trabajo['nombre'] = 'Dibujando las muestras'
            ok = _correr(['muestras', '--', trabajo['episodio']])
    except Exception as error:
        trabajo['salida'] += f'\nError del panel: {error}'
    finally:
        trabajo.update(ok=ok, ocupado=False)


def empezar(d):
    args = orden(d)
    with candado:
        if trabajo['ocupado']:
            raise ValueError('Ya hay un trabajo en marcha; espera a que termine.')
        nombre = {'nuevo': 'Escribiendo el guion', 'muestras': 'Dibujando las muestras', 'producir': 'Generando el video',
                  'otro': 'Escribiendo otra historia', 'volver': 'Recuperando el guion anterior'}[args[0]]
        if args[0] in ('nuevo', 'producir'):
            nombre += {'prueba': ' de prueba', 'real': ' real', 'codex': ' con Codex'}[d['modo']]
        trabajo.update(ocupado=True, nombre=nombre, salida='', ok=None, accion=args[0], desde=time.time(), episodio=d.get('episodio') or '', redes={})
    threading.Thread(target=_trabajar, args=(args,), daemon=True).start()


def _publicar(p):
    bien = True
    try:
        publicar.registrar(p)
        for red in p['redes']:
            nombre = publicar.REDES[red]
            trabajo['nombre'] = f"{'Publicando' if p['real'] else 'Probando'} en {nombre}"
            r = publicar.lanzar(red, p['video'], p['real'])
            trabajo['redes'] = {**trabajo['redes'], red: r}
            trabajo['salida'] += f"{nombre}: {r['texto']}\n"
            bien = bien and r['clase'] != 'mal'
    except Exception as error:
        bien = False
        trabajo['salida'] += f'No se pudo seguir: {error}\n'
    finally:
        trabajo.update(ok=bien, ocupado=False)


def empezar_publicar(d):
    p = publicar.pedido(d)
    with candado:
        if trabajo['ocupado']:
            raise ValueError('Ya hay un trabajo en marcha; espera a que termine.')
        trabajo.update(ocupado=True, nombre='Preparando el video', salida='', ok=None, accion='publicar' if p['real'] else 'probar', desde=time.time(), episodio='', redes={})
    threading.Thread(target=_publicar, args=(p,), daemon=True).start()


def _archivos(carpeta):
    return {'hoja': carpeta / 'salida' / 'muestras' / 'hoja.jpg', 'video': carpeta / 'salida' / f'{carpeta.name}.mp4', 'borrador': video.ruta_borrador(carpeta)}


@functools.lru_cache(maxsize=256)
def _dura(ruta, _fecha):
    """Segundos del video; la fecha solo sirve para volver a medir si se rehace."""
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(ruta)], capture_output=True, text=True,
                           timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return round(float(r.stdout))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0


def _faltan(ep, carpeta):
    return sum(voces.falta(t, carpeta) for t in ep['tomas'])


def vuelven():
    hora = time.localtime(voces.cupo_vuelve()) if voces.cupo_vuelve() else None
    return f"{hora.tm_hour % 12 or 12}:{hora.tm_min:02d} {'a' if hora.tm_hour < 12 else 'p'}. m." if hora else '3 a. m.'


def voces_libres():
    """Voces gratis que quedan, contando las grabadas desde las 3 a. m., cuando Gemini renueva el cupo."""
    # shortcut: una voz rehecha cuenta una sola vez; llevar un registro si el aviso falla seguido.
    if voces.cupo_vuelve():
        return 0
    ahora = time.localtime()
    inicio = time.mktime((ahora.tm_year, ahora.tm_mon, ahora.tm_mday - (ahora.tm_hour < 3), 3, 0, 0, 0, 0, -1))
    hechas = [*tio.EPISODIOS.glob('ep*/voces/*.wav'), *voces.GUIAS_VOZ.glob('*.wav')]
    return max(0, CUPO_DIARIO - sum(a.stat().st_mtime >= inicio for a in hechas))


def _partes(tomas):
    """Qué paso de la receta viral cumple cada escena; el programa ya exige este orden al escribir."""
    guia = next((i for i, t in enumerate(tomas) if t.get('escena') == 'celular'), len(tomas))
    return ['guia' if t.get('escena') == 'celular' else 'cierre' if t.get('escena') == 'cierre' else 'remate' if i > guia
            else 'gancho' if i == 0 else 'giro' if i == guia - 1 else 'lio' if i == 1 else 'empeora' for i, t in enumerate(tomas)]


def episodios():
    lista, fichas = [], guion.personajes()
    for carpeta in sorted(tio.EPISODIOS.glob('ep*'), reverse=True):
        try:
            ep = guion.completar(json.loads((carpeta / 'episodio.json').read_text(encoding='utf-8')))
            errores = guion.validar(ep, carpeta)
            tomas = [t for t in ep['tomas'] if isinstance(t, dict)]
            fechas = {k: int(a.stat().st_mtime) if a.exists() else 0 for k, a in _archivos(carpeta).items()}
            ve = 'video' if fechas['video'] else 'borrador'
            lista.append({
                'id': carpeta.name, 'numero': ep['numero'], 'titulo': ep['titulo'], 'errores': errores,
                'musica': NOMBRES_MUSICA.get((ep.get('musica') or {}).get('busca', ''), (ep.get('musica') or {}).get('busca', '')),
                'anterior': bool(tio.anteriores(carpeta)), 'avisos': ep.get('avisos') or [],
                'publico': guion.GUIAS.get((ep.get('opciones') or {}).get('publico'), {}).get('nombre', ''),
                'humor': NOMBRES['humores'].get((ep.get('opciones') or {}).get('humor'), ''),
                'modo': (ep.get('opciones') or {}).get('modo') or '', 'viral': ep.get('viral') or {}, 'pregunta': ep.get('pregunta_final') or '', 'descripcion': ep.get('descripcion') or '',
                'faltan': 0 if errores else _faltan(ep, carpeta),
                'lugares': [NOMBRES['lugares'].get(x, x) for x in dict.fromkeys(t.get('lugar') or 'taller' for t in tomas if t.get('escena') == 'taller')],
                'dialogo': [{'quien': fichas.get(t.get('voz'), {}).get('nombre', ''), 'texto': t.get('texto') or '', 'parte': guion.PASOS[p]['nombre']} for t, p in zip(tomas, _partes(tomas)) if t.get('texto')],
                'equipo': NOMBRES['guias_equipo'].get(next((t['celular'].get('equipo') or 'celular' for t in tomas if t.get('celular')), ''), ''),
                'segundos': _dura(_archivos(carpeta)[ve], fechas[ve]) if fechas[ve] else 0,
                'cambio': max(int((carpeta / 'episodio.json').stat().st_mtime), fechas['video'], fechas['borrador']), **fechas})
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            lista.append({'id': carpeta.name, 'numero': '', 'titulo': carpeta.name, 'errores': [f'No se puede leer el guion ({type(error).__name__}).'], 'musica': '',
                          'faltan': 0, 'lugares': [], 'dialogo': [], 'hoja': 0, 'video': 0, 'borrador': 0, 'anterior': False, 'avisos': [], 'publico': '', 'humor': '', 'modo': '',
                          'viral': {}, 'pregunta': '', 'descripcion': '', 'equipo': '', 'segundos': 0, 'cambio': 0})
    return lista


def opciones():
    lista = {k: [{'id': i, 'nombre': NOMBRES[k].get(i, i), 'detalle': texto} for i, texto in guion.CATALOGO[k].items()] for k in NOMBRES}
    lista['personajes'] = [{'id': q, 'nombre': f['nombre'], 'detalle': f['quien'], 'ficha': f, 'original': guion.FICHAS[q],
                            'grupo': next(g for g, ids in guion.CATALOGO['grupos'].items() if q in ids)} for q, f in guion.personajes().items()]
    lista['reglas'], lista['reglas_ia'] = guion.REGLAS_PANEL, guion.REGLAS
    lista['consideraciones'] = guion.consideraciones()
    lista['pasos'] = [{'id': k, **guion.PASOS[k], 'original': guion.PASOS[k]['texto'], 'texto': x} for k, x in guion.pasos().items()]
    lista['largo_paso'], lista['max_consideraciones'], lista['max_ajuste'] = guion.LARGO_PASO, guion.MAX_CONSIDERACIONES, guion.MAX_AJUSTE
    lista['objetos'] = [{'id': k, 'detalle': v['es'], 'malogrado': bool(v.get('malogrado'))} for k, v in guion.CATALOGO['objetos'].items()]
    lista['temas_actuales'] = guion.CATALOGO['temas_actuales']
    lista['oficios_grupo'] = guion.CATALOGO['oficios_grupo']
    lista['largos'], lista['max_personajes'] = guion.LARGOS, guion.MAX_PERSONAJES
    lista['publico'] = [{'id': k, 'nombre': g['nombre'], 'detalle': ' → '.join(p['titulo'] for p in g['pasos'])} for k, g in guion.GUIAS.items()]
    lista['musica'] = [{'id': c['busca'], 'nombre': NOMBRES_MUSICA.get(c['busca'], c['busca']), 'detalle': c['cuando']} for c in guion.MUSICA['canciones']]
    return lista


class Pagina(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def responder(self, cuerpo, tipo='application/json; charset=utf-8', codigo=200, extra=()):
        if not isinstance(cuerpo, bytes):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        for k, v in (('Content-Type', tipo), ('Content-Length', len(cuerpo)), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'), *extra):
            self.send_header(k, str(v))
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except ConnectionError:
            pass

    def enviar(self, cuerpo, tipo):
        """Archivo entero o el pedazo pedido: sin esto el navegador no puede adelantar videos ni canciones."""
        rango = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range') or '')
        if not rango or int(rango[1]) >= len(cuerpo):
            return self.responder(cuerpo, tipo, extra=[('Accept-Ranges', 'bytes')])
        desde, hasta = int(rango[1]), min(int(rango[2] or len(cuerpo)), len(cuerpo) - 1)
        self.responder(cuerpo[desde:hasta + 1], tipo, 206, [('Accept-Ranges', 'bytes'), ('Content-Range', f'bytes {desde}-{hasta}/{len(cuerpo)}')])

    def propio(self):
        """Solo esta página puede dar órdenes: otra web abierta en el navegador, no."""
        return self.headers.get('Host') in (f'127.0.0.1:{PUERTO}', f'localhost:{PUERTO}')

    def do_GET(self):
        ruta = unquote(urlsplit(self.path).path)
        if not self.propio():
            return self.responder({'error': 'No permitido'}, codigo=403)
        if ruta == '/':
            return self.responder((guion.B / 'panel.html').read_bytes(), 'text/html; charset=utf-8')
        if ruta == '/estado':
            return self.responder({'panel': 'tio-chambatex', 'opciones': opciones(), 'episodios': episodios(), 'libres': voces_libres(), 'cupo': CUPO_DIARIO, 'vuelven': vuelven(), 'revisa': tio.siguiente() if tio.en_revision() else 0,
                                   'trabajo': {**trabajo, 'segundos': int(time.time() - trabajo['desde'])}})
        if ruta == '/trabajo':
            return self.responder({**trabajo, 'segundos': int(time.time() - trabajo['desde'])})
        if ruta == '/publicar':
            return self.responder(publicar.estado())
        partes = ruta.strip('/').split('/')
        archivo = None
        if len(partes) == 3 and partes[0] == 'archivo':
            carpeta = next((c for c in tio.EPISODIOS.glob('ep*') if c.name == partes[1]), None)
            archivo = carpeta and _archivos(carpeta).get(partes[2])
        elif len(partes) == 2 and partes[0] == 'publicable':
            archivo = next((Path(v['ruta']) for v in publicar.videos() if v['id'] == partes[1]), None)
        elif len(partes) == 2 and partes[0] == 'musica' and partes[1] in [c['busca'] for c in guion.MUSICA['canciones']]:
            try:
                archivo = montaje.cancion(partes[1])
            except FileNotFoundError:
                pass
        else:
            for prefijo, base in (('/motor/', guion.B / 'motor'), ('/vendor/', ESTATICOS)):
                if ruta.startswith(prefijo):
                    pedido = (base / ruta[len(prefijo):]).resolve()
                    archivo = pedido if pedido.is_relative_to(base.resolve()) else None
        if not archivo or not archivo.is_file():
            return self.responder({'error': 'No existe'}, codigo=404)
        tipos = {'.js': 'text/javascript', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'}
        self.enviar(archivo.read_bytes(), tipos.get(archivo.suffix) or mimetypes.guess_type(archivo.name)[0] or 'application/octet-stream')

    def do_POST(self):
        if not self.propio() or self.headers.get('Origin') not in (URL, f'http://localhost:{PUERTO}'):
            return self.responder({'error': 'No permitido'}, codigo=403)
        try:
            largo = int(self.headers.get('Content-Length') or 0)
            if largo > 20000:
                raise ValueError('Pedido demasiado grande.')
            datos = json.loads(self.rfile.read(largo) or b'{}')
            if not isinstance(datos, dict):
                raise ValueError('Pedido no válido.')
            if self.path == '/cerrar':
                if trabajo['ocupado']:
                    raise ValueError('Hay un trabajo en marcha.')
                self.responder({'ok': True})
                return threading.Thread(target=self.server.shutdown).start()
            if self.path == '/prompt':
                return self.responder(ver_prompt(datos))
            if self.path == '/tendencias':
                return self.responder({'temas': guion.tendencias()})
            if self.path == '/idea':
                return self.responder({'idea': inventar(datos)})
            if self.path == '/personaje':
                try:
                    with candado:
                        guion.guardar_personaje(datos.get('quien_es'), datos)
                except OSError:
                    return self.responder({'error': 'No se pudo guardar la ficha. Cierra personajes.json si lo tienes abierto y prueba otra vez.', 'campo': ''}, codigo=500)
                return self.responder({'personajes': opciones()['personajes']})
            if self.path == '/consideraciones':
                try:
                    with candado:
                        guion.guardar_consideraciones(datos.get('texto'))
                except OSError:
                    return self.responder({'error': 'No se pudo guardar. Cierra consideraciones.txt si lo tienes abierto y prueba otra vez.'}, codigo=500)
                return self.responder({'texto': guion.consideraciones()})
            if self.path == '/pasos':
                try:
                    with candado:
                        guion.guardar_pasos(datos.get('pasos'))
                except OSError:
                    return self.responder({'error': 'No se pudo guardar. Cierra pasos_viral.json si lo tienes abierto y prueba otra vez.', 'campo': ''}, codigo=500)
                return self.responder({'pasos': opciones()['pasos']})
            if self.path == '/aprobar':
                publicar.aprobar(datos.get('episodio'))
                return self.responder(publicar.estado())
            if self.path == '/publicar':
                empezar_publicar(datos)
                return self.responder({'ok': True})
            empezar(datos)
            self.responder({'ok': True})
        except (ValueError, TypeError) as error:
            self.responder({'error': str(error), 'campo': getattr(error, 'campo', '')}, codigo=400)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # en Windows, True dejaría dos paneles en el mismo puerto
    daemon_threads = True
    request_queue_size = 64  # el navegador pide muchos archivos juntos; con 5 rechaza algunos


def _cerrar_anterior():
    """Un solo panel: cierra el viejo si está libre. Devuelve False si está trabajando y hay que dejarlo."""
    try:
        with urllib.request.urlopen(URL + '/estado', timeout=5) as r:
            estado = json.load(r)
    except (OSError, ValueError):
        return True
    if estado.get('panel') != 'tio-chambatex':
        raise SystemExit(f'El puerto {PUERTO} lo usa otro programa.')
    if estado['trabajo']['ocupado']:
        return False
    urllib.request.urlopen(urllib.request.Request(URL + '/cerrar', b'{}', {'Origin': URL}), timeout=5).close()
    time.sleep(1)
    return True


def abrir(mostrar=True):
    libre = _cerrar_anterior()
    servidor = Servidor(('127.0.0.1', PUERTO), Pagina) if libre else None
    print(f'Panel del Tío ChambaTex: {URL}')
    if mostrar:
        webbrowser.open(URL)
    if servidor:
        servidor.serve_forever()
        servidor.server_close()
