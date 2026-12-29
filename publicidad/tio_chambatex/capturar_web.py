"""Saca las pantallas REALES de ChambaTex para la guía, en celular y en computadora, con datos ficticios.

python -X utf8 capturar_web.py [--web CARPETA_DE_LA_WEB]

Copia el código de la web a una carpeta temporal, crea ahí una base vacía, siembra datos ficticios, recorre los pasos y
guarda cada pantalla (su HTML y sus estilos) en motor/web.js. No toca la base de la PC ni la de producción, no publica nada
y no aparece ningún usuario real. Al final compara los títulos con www.chambatex.pe y avisa si la web cambió.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

B = Path(__file__).resolve().parent
PROYECTO = Path('D:/proyectos/chambatex')
WEB = PROYECTO / '.claude/worktrees/clientes-icono-y-captura'  # la versión publicada el 29-12-2026
PARTES = 'api armado avisos chat comunidad config cuentas directorio guia opiniones q resenas sitio static supabase telegram_bot templates scripts manage.py'.split()
PUERTO = 8198
URL = f'http://127.0.0.1:{PUERTO}'
EQUIPOS = {'celular': (390, 646), 'pc': (1180, 760)}

SEMBRAR = r'''
import json, os
from datetime import timedelta
import django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from django.test import Client
from django.utils import timezone
from avisos.models import Aviso, PedidoVisto
from cuentas.models import Usuario
from directorio.models import Especialidad, Perfil, Prenda, Zona
ahora = timezone.now()
zona = lambda n: Zona.objects.get(nombre=n)
def cuenta(n, nombre, rol):
    u = Usuario.objects.create_user(f'90000000{n}', nombre, rol=rol, celular_verificado=True)
    u.set_password('solo-local-123'); u.save()
    return u
def ficha(n, nombre, tipo, prendas=(), **mas):
    u = cuenta(n, nombre, tipo)
    p = Perfil.objects.create(tipo=tipo, nombre=nombre, dueno=u, verificado=True, whatsapp_anuncio=f'90000000{n}', **mas)
    p.prendas.set(Prenda.objects.filter(nombre__in=prendas))
    return u, p
rosa = ficha(1, 'Taller Rosa', 'taller', ['Polos', 'Shorts'], zona=zona('Gamarra'), capacidad_semana=900, pedido_minimo=100, trabajadores=8,
             anios_experiencia=9, descripcion='Confección de polos en algodón. Trabajamos con muestra aprobada.')
mila = ficha(2, 'Taller Milagros', 'taller', ['Polos'], zona=zona('Gamarra'), descripcion='Taller de confección.')
lucho = ficha(3, 'Taller Don Lucho', 'taller', ['Casacas', 'Buzos'], zona=zona('Ate'), descripcion='Casacas y buzos.')
nelly = ficha(4, 'Confecciones Nelly', 'taller', ['Vestidos', 'Blusas'], zona=zona('La Victoria'), descripcion='Vestidos y blusas.')
beto = ficha(5, 'Beto Ramos', 'maquinista', zona=zona('Gamarra'), especialidad=Especialidad.objects.get(nombre='Remalladora'))
marca = cuenta(6, 'Marca Valeria', 'marca')
for i, (prendas, cant, z) in enumerate([('polos', 800, 'Gamarra'), ('casacas', 300, 'La Victoria'), ('vestidos', 450, 'Ate'), ('shorts', 600, 'Gamarra')]):
    PedidoVisto.objects.create(ref=f'g{i}', prendas=prendas, cantidad=cant, zona=zona(z), whatsapp=f'90000001{i}', publicado=ahora - timedelta(minutes=40 + 95 * i))
for i, (quien, titulo, oficio, detalle) in enumerate([(mila, 'Se necesita remalladora', 'remalladora', 'Producción continua. Traer DNI.'),
                                              (lucho, 'Se necesita rectista', 'rectista', 'Trabajo de lunes a sábado.'),
                                              (nelly, 'Busco ayudante de costura', 'ayudante-de-costura', 'Para habilitar y limpiar prendas.')]):
    quien[1].busca_personal.set(Especialidad.objects.filter(slug=oficio))  # es lo que cuenta el filtro «Oficio que buscan»
    Aviso.objects.create(autor=quien[0], perfil=quien[1], tipo='personal', titulo=titulo, detalle=detalle, pago='Pago semanal', zona=quien[1].zona,
                         creado=ahora - timedelta(minutes=35 + 70 * i), vence=ahora + timedelta(days=20))
for i, (quien, que) in enumerate([(lucho, 'recta industrial'), (nelly, 'remalladora')]):
    Aviso.objects.create(autor=quien[0], perfil=quien[1], tipo='venta', categoria='maquina', titulo=f'Vendo {que}', detalle='Operativa, se prueba en el taller.',
                         zona=quien[1].zona, creado=ahora - timedelta(hours=5 + i), vence=ahora + timedelta(days=20))
def sesion(u):
    c = Client(); c.force_login(u); return c.cookies['sessionid'].value
print(json.dumps({'taller': sesion(rosa[0]), 'maquinista': sesion(beto[0]), 'marca': sesion(marca), 'ficha': rosa[1].slug,
                  'aviso': Aviso.objects.get(titulo='Se necesita remalladora').pk, 'pedido': PedidoVisto.objects.get(ref='g0').pk}))
'''

# Deja la página quieta y sin programas: estilos adentro, imágenes incrustadas y lo escrito en los campos a la vista.
FOTO = r'''async () => {
  for (let y = 0; y < document.documentElement.scrollHeight; y += 500) { scrollTo(0, y); await new Promise(r => setTimeout(r, 25)); }
  scrollTo(0, 0);
  const dato = async u => { const b = await (await fetch(u)).blob(); return new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(b); }); };
  let css = '';
  for (const hoja of document.styleSheets) {
    let reglas = [...hoja.cssRules].filter(r => !/^@keyframes/.test(r.cssText)).map(r => r.cssText).join('\n');
    for (const [todo, , ruta] of [...reglas.matchAll(/url\((["']?)(?!["']|data:|#|%23)(.*?)\1\)/g)]) {
      const u = new URL(ruta, hoja.href || location.href);
      reglas = reglas.replaceAll(todo, /\.woff2?$/.test(u.pathname) ? `url("../../..${u.pathname}")` : `url("${await dato(u.href)}")`);
    }
    css += hoja.media.mediaText ? `@media ${hoja.media.mediaText}{${reglas}}` : reglas;
  }
  for (const i of document.querySelectorAll('img')) { if (i.currentSrc || i.src) i.setAttribute('src', await dato(i.currentSrc || i.src)); i.removeAttribute('srcset'); i.removeAttribute('loading'); }
  for (const i of document.querySelectorAll('input')) { if (i.type === 'hidden' || i.type === 'password') i.removeAttribute('value'); else if (i.type === 'checkbox' || i.type === 'radio') i.toggleAttribute('checked', i.checked); else i.setAttribute('value', i.value); }
  for (const t of document.querySelectorAll('textarea')) t.textContent = t.value;
  for (const o of document.querySelectorAll('option')) o.toggleAttribute('selected', o.selected);
  document.querySelectorAll('script,noscript,template,link,style,iframe,video,meta,title').forEach(n => n.remove());
  const nada = document.createTreeWalker(document, NodeFilter.SHOW_COMMENT), sobra = []; while (nada.nextNode()) sobra.push(nada.currentNode); sobra.forEach(n => n.remove());
  const raiz = [...document.documentElement.attributes].map(a => `${a.name}="${a.value.replaceAll('"', '&quot;')}"`).join(' ');
  return { css, raiz, cuerpo: document.body.outerHTML.replace(/\s{2,}/g, ' ') };
}'''


def pantallas(s):
    """(nombre, quién entra, ruta, preparación, qué se toca). Los pasos de guias.json usan estos nombres."""
    def filtrar(p, equipo):
        if equipo == 'celular':
            p.get_by_role('button', name=re.compile('^Filtros')).first.click()
            p.wait_for_timeout(500)
    def buscar(p, _):
        p.locator('main input[name=q]:visible').first.fill('Polos Gamarra')
    def llenar(p, _):
        p.locator('[name=titulo]:visible').first.fill('Se necesita remalladora')
        p.locator('textarea[name=detalle]:visible').first.fill('Para coser polos. Producción continua.')
    texto = lambda t, sitio='main': lambda p: p.locator(f'{sitio} :is(a,button,label):visible', has_text=re.compile(t)).first
    return [
        ('inicio-clientes', None, '/', None, texto('Busco clientes')),
        ('inicio-chamba', None, '/', None, texto('Busco chamba')),
        ('inicio-taller', None, '/', None, texto('Busco taller')),
        ('inicio-publicar', None, '/', None, texto('^\\s*Publicar( aviso)?\\s*$', 'body')),
        ('pedidos', None, '/avisos/?tipo=taller', None, lambda p: p.locator(f'main a[href*="/avisos/pedido/{s["pedido"]}/"]:visible').first),
        ('pedido', 'taller', f'/avisos/pedido/{s["pedido"]}/', None, texto('Escribirle|WhatsApp')),
        ('avisos', None, '/avisos/?tipo=personal', filtrar, texto('^\\s*Remalladora', 'body')),
        ('aviso', 'maquinista', f'/avisos/{s["aviso"]}/', None, texto('^\\s*WhatsApp')),
        ('talleres', None, '/talleres/', buscar, texto('^\\s*Buscar\\s*$')),
        ('ficha', 'marca', f'/talleres/{s["ficha"]}/', None, texto('por WhatsApp')),
        ('cuenta', None, '/cuenta/entrar/?next=/avisos/nuevo/', None, texto('Crear mi cuenta gratis')),
        ('publicar', 'taller', '/avisos/nuevo/', llenar, texto('^\\s*Publicar')),
    ]


def recorrer(equipo, s, ver):
    from playwright.sync_api import sync_playwright
    ancho, alto = EQUIPOS[equipo]
    fotos, titulos = {}, {}
    with sync_playwright() as p:
        nav = p.chromium.launch(headless=True)
        for nombre, quien, ruta, prepara, toca in pantallas(s):
            c = nav.new_context(viewport={'width': ancho, 'height': alto}, color_scheme='light', locale='es-PE', is_mobile=equipo == 'celular', has_touch=equipo == 'celular')
            c.add_init_script('try{localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}')
            if quien:
                c.add_cookies([{'name': 'sessionid', 'value': s[quien], 'url': URL}])
            pag = c.new_page()
            pag.goto(URL + ruta)
            pag.wait_for_timeout(300)
            if ruta.split('?')[0] not in pag.url:
                raise SystemExit(f'{equipo}/{nombre}: la web llevó a {pag.url} en vez de {ruta}.')
            if not quien and equipo == 'pc':
                titulos[ruta] = pag.locator('h1').first.inner_text()
            luego = pag.get_by_role('button', name='Ahora no')
            if luego.count() and luego.first.is_visible():  # el recordatorio de la dirección tapa lo que se explica
                luego.first.click()
                pag.wait_for_timeout(600)
            if prepara:
                prepara(pag, equipo)
            boton = toca(pag)
            if not boton.count():
                if ver:
                    pag.screenshot(path=str(Path(ver) / f'{nombre}_{equipo}.png'))
                raise SystemExit(f'{equipo}/{nombre}: no encontré el botón que se toca. La web cambió: corrige pantallas() y guias.json.')
            boton.evaluate('n => n.setAttribute("data-toca", "")')
            print(f'  {equipo}/{nombre}: «{" ".join(boton.inner_text().split())[:60]}»', flush=True)
            if ver:
                pag.screenshot(path=str(Path(ver) / f'{nombre}_{equipo}.png'))
            fotos[f'{equipo}/{nombre}'] = pag.evaluate(FOTO)
            c.close()
        nav.close()
    return fotos, titulos


def capturar(s, ver=None):
    estilos, fuera, titulos = [], {}, {}
    with ThreadPoolExecutor() as hilos:
        for fotos, t in hilos.map(lambda e: recorrer(e, s, ver), EQUIPOS):
            titulos.update(t)
            for nombre, foto in fotos.items():
                if foto['css'] not in estilos:
                    estilos.append(foto['css'])
                fuera[nombre] = {'css': estilos.index(foto['css']), 'raiz': foto['raiz'], 'cuerpo': foto['cuerpo']}
    return estilos, fuera, titulos


def comparar(titulos):
    """Los títulos públicos deben ser los mismos que se ven hoy en la web real (solo se leen)."""
    distintos = []
    for ruta, aqui in titulos.items():
        try:
            pide = urllib.request.Request('https://chambatex.pe' + ruta, headers={'User-Agent': 'Mozilla/5.0'})
            alla = re.search(r'<h1[^>]*>(.*?)</h1>', urllib.request.urlopen(pide, timeout=20).read().decode(), re.S)
            alla = ' '.join(re.sub(r'<[^>]+>', ' ', alla.group(1)).split()) if alla else ''
        except OSError as e:
            distintos.append(f'{ruta}: no se pudo comparar ({e})')
            continue
        junta = lambda t: re.sub(r'\W', '', t).lower()
        if junta(alla) != junta(aqui):
            distintos.append(f'{ruta}: la web dice «{alla}» y la copia «{" ".join(aqui.split())}»')
    return distintos


def main():
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('--web', type=Path, default=WEB, help='carpeta con el código de la versión publicada')
    a.add_argument('--ver', help='guarda además cada pantalla como imagen en esta carpeta')
    a = a.parse_args()
    entorno = {k: v for k, v in os.environ.items() if not re.search('SUPABASE|DATABASE|TELEGRAM|VAPID', k)}
    entorno.update(SECRET_KEY='solo-local', DEBUG='1', PYTHONUTF8='1', PYTHONWARNINGS='ignore', PYTHONPATH=str(PROYECTO / '.venv/Lib/site-packages'))
    with tempfile.TemporaryDirectory(prefix='tio_web_', ignore_cleanup_errors=True) as tmp:
        copia = Path(tmp)
        for parte in PARTES:
            origen = a.web / parte
            if origen.is_dir():
                shutil.copytree(origen, copia / parte, ignore=shutil.ignore_patterns('*.bak*', '__pycache__', '.env*'))
            elif origen.is_file():
                shutil.copy2(origen, copia / parte)
        (copia / 'datos').mkdir(exist_ok=True)
        corre = lambda *c: subprocess.run([sys.executable, *c], cwd=copia, env=entorno, capture_output=True, text=True, encoding='utf-8')
        print('Creando la base vacía…', flush=True)
        for orden in (['manage.py', 'migrate'], ['-c', SEMBRAR]):
            r = corre(*orden)
            if r.returncode:
                raise SystemExit(r.stderr[-1500:])
        s = json.loads(r.stdout.strip().splitlines()[-1])
        print('Recorriendo la web…', flush=True)
        servidor = subprocess.Popen([sys.executable, 'manage.py', 'runserver', f'127.0.0.1:{PUERTO}', '--noreload'], cwd=copia, env=entorno,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    urllib.request.urlopen(URL, timeout=5)
                    break
                except OSError:
                    time.sleep(.5)
            estilos, fuera, titulos = capturar(s, a.ver)
        finally:
            servidor.terminate()
            servidor.wait()
    datos = json.dumps({'equipos': EQUIPOS, 'estilos': estilos, 'pantallas': fuera}, ensure_ascii=False).replace('</', '<\\/')
    (B / 'motor/web.js').write_text(f'// Lo escribe capturar_web.py: pantallas reales de ChambaTex con datos ficticios. No se edita a mano.\nconst WEB={datos};\n', encoding='utf-8')
    print(f'Listo: {len(fuera)} pantallas en motor/web.js ({(B / "motor/web.js").stat().st_size // 1024} KB).')
    distintos = comparar(titulos)
    print('\n'.join(['OJO, revisa estas pantallas contra la web en vivo:', *distintos]) if distintos else 'Los títulos coinciden con chambatex.pe.')


if __name__ == '__main__':
    main()
