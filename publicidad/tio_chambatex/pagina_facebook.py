"""Un episodio como reel e historia de la página de Facebook ChambaTex, con la cuenta y el turno del monitor, sin ventana.

    python pagina_facebook.py tio_ep2          ensayo: lo deja listo y se detiene antes de publicar
    python pagina_facebook.py tio_ep2 --real   publica lo que falte; cada destino se intenta una sola vez

Son los pasos que publicaron el episodio 1 el 28-12-2026. La última línea es el resultado en JSON."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys

import publicar

FB = 'https://www.facebook.com'


def _plano(texto):
    return re.sub(r'[^\wáéíóúñ]+', '', texto.lower())


def _boton(p, nombre):
    return p.get_by_role('button', name=re.compile(f'^{nombre}$')).last


def _ve(x):
    return x.count() and x.last.is_visible()


def _exigir(bien, texto):
    if not bien:
        raise RuntimeError(texto)


@contextmanager
def _pagina(real):
    """El navegador de la cuenta de la campaña, actuando como la página. Las mismas reglas que los grupos, menos sus topes."""
    sys.path.insert(0, str(publicar.MONITOR))
    import cliente_reparto
    import ejecutar_publicidad as monitor
    campana = monitor.cargar()[publicar.CAMPANA]
    cuenta = monitor._cuenta(campana['redes']['facebook']['cuenta'], 'facebook')
    actor = cuenta.get('actor') or {}
    _exigir(actor.get('tipo') == 'pagina_facebook' and actor.get('id'), 'La cuenta de Facebook no tiene una página en el monitor.')
    _exigir(cuenta.get('estado_sesion') == 'activa', 'Falta iniciar sesión en Facebook desde el monitor.')
    ahora = datetime.now(monitor.LIMA)
    if real:
        registro = json.loads(Path(monitor.abrir_sesion.REGISTRO).read_text(encoding='utf-8-sig'))
        _exigir((registro.get('config') or {}).get('publicacion_pausada') is not True, 'Toda la publicidad está en pausa.')
        _exigir(monitor._ventana(ahora), 'Solo se publica entre las 08:00 y las 21:00.')
    pausa = monitor._guardia().estado_cuenta(cuenta['id'], 'facebook', ahora).get('pausa_hasta')
    _exigir(not pausa or monitor.fecha(pausa) <= ahora, 'Facebook tiene la cuenta en descanso.')
    ruta, directorio, puerto = monitor._perfil(cuenta, 'facebook')
    _exigir(monitor._esperar_perfil(ruta, directorio, 10), 'El monitor está usando la cuenta de Facebook. Prueba en unos minutos.')
    try:
        os.environ.update(CHAMBATEX_FB_PROFILE=str(ruta), CHAMBATEX_FB_PROFILE_DIR=directorio or 'Default', CHAMBATEX_FB_CDP=str(puerto),
                          CHAMBATEX_FB_ACTOR_ID=str(actor['id']), CHAMBATEX_FB_ACTOR_NOMBRE=actor.get('nombre') or '')
        sys.path.insert(0, str(publicar.RAIZ / 'publicidad'))
        import facebook_bot
        with facebook_bot.BotFacebook(headless=True) as bot:
            bot.page.set_viewport_size({'width': 1440, 'height': 900})
            bot.abrir(espera_login=5)
            _exigir(bot._asegurar_actor(), 'No se pudo entrar como la página ChambaTex.')
            bot.page.on('dialog', lambda d: d.accept())
            yield bot, str(actor['id'])
    finally:
        cliente_reparto.soltar_perfil(ruta, directorio)
        cliente_reparto.retirar_pedido(ruta, directorio)


def _ids(p, actor):
    p.goto(f'{FB}/profile.php?id={actor}&sk=reels_tab', wait_until='domcontentloaded')
    p.wait_for_timeout(7000)
    return set(re.findall(r'/reel/(\d+)', ' '.join(p.locator('a[href*="/reel/"]').evaluate_all('l => l.map(a => a.href)'))))


def _lista_para_salir(bot):
    """Sin etiqueta de IA y como la página: se comprueba justo antes del botón."""
    p = bot.page
    vistos = [x for x in p.locator('[role=switch], input[type=checkbox]').all() if x.is_visible()]
    estados = [(x.get_attribute('aria-label') or '', x.get_attribute('aria-checked') or str(x.is_checked()).lower()) for x in vistos]
    print('Interruptores:', estados, flush=True)
    ia = [v for n, v in estados if re.search(r'\bIA\b', n)] or [v for _, v in estados][:1]
    _exigir(ia and ia[0] == 'false', 'No se pudo confirmar que la etiqueta de IA esté apagada.')
    _exigir(bot._asegurar_actor(), 'No se pudo confirmar que se publica como la página.')


def _constancia(p, nombre, texto):
    import captura_telegram
    foto = captura_telegram.capturar(p, 'facebook', nombre)
    if not foto or not captura_telegram.enviar_foto(foto, texto):
        captura_telegram.enviar_texto(texto)


def _reel(bot, actor, video, marcar, real):
    p = bot.page
    antes = _ids(p, actor)
    _exigir(antes, 'No se pudieron leer los reels de la página.')
    p.goto(f'{FB}/reels/create', wait_until='domcontentloaded')
    p.wait_for_timeout(5000)
    p.locator('[role=dialog]').filter(has_text='Crear reel').last.locator('input[type=file]').first.set_input_files(video['ruta'])
    p.wait_for_timeout(20000)
    caja = p.locator('[role=dialog] [contenteditable=true]')
    for _ in range(3):
        if _ve(caja):
            break
        _boton(p, 'Siguiente').click()
        p.wait_for_timeout(5000)
    caja.last.click()
    texto = video['mensaje'].replace('*', '')
    for i, linea in enumerate(texto.split('\n')):
        if i:
            p.keyboard.press('Enter')
        if linea:
            p.keyboard.insert_text(linea)
        p.wait_for_timeout(300)
    p.wait_for_timeout(1500)
    _exigir(_plano(caja.last.inner_text()) == _plano(texto), 'El texto del reel no quedó igual.')
    _exigir(p.get_by_text('Cualquiera dentro y fuera').count(), 'El reel no está en público.')
    _lista_para_salir(bot)
    boton = _boton(p, 'Publicar')
    _exigir(boton.is_enabled(), 'El botón Publicar del reel no se activó.')
    if not real:
        return ''
    marcar()
    boton.click()
    for _ in range(20):
        p.wait_for_timeout(3000)
        if _ve(no := p.get_by_role('button', name=re.compile('^Ahora no$'))):
            no.last.click()
        if not _ve(caja):
            break
    p.wait_for_timeout(8000)
    for _ in range(5):
        if nuevos := _ids(p, actor) - antes:
            enlace = f'{FB}/reel/{min(nuevos)}'
            _constancia(p, 'Página ChambaTex reel', f'✅ Reel publicado en la página ChambaTex: {video["id"]}\n{enlace}')
            return enlace
        p.wait_for_timeout(20000)
    raise RuntimeError('Facebook no mostró el reel nuevo.')


def _historia(bot, _actor, video, marcar, real):
    p = bot.page
    p.goto(f'{FB}/stories/create', wait_until='domcontentloaded')
    p.wait_for_timeout(5000)
    p.locator('input[type=file]').first.set_input_files(video['ruta'])
    p.wait_for_timeout(15000)
    _lista_para_salir(bot)
    boton = _boton(p, 'Compartir en historia')
    _exigir(boton.is_enabled(), 'El botón de la historia no se activó.')
    if not real:
        return ''
    marcar()
    boton.click()
    for _ in range(30):
        p.wait_for_timeout(3000)
        if 'stories/create' not in p.url:
            p.wait_for_timeout(8000)
            _constancia(p, 'Página ChambaTex historia', f'✅ Historia publicada en la página ChambaTex: {video["id"]}')
            return p.url
    raise RuntimeError('Facebook no confirmó la historia.')


PASOS = {'reel': _reel, 'historia': _historia}


def publicar_en(bot, actor, video, real, pasos=PASOS):
    """{destino: {ok, texto}}. Lo ya intentado no se repite; si uno falla, el otro sigue, salvo que Facebook pida verificar."""
    salida = {}
    for destino in publicar.faltan_en_pagina(video['id']):
        def marcar(d=destino, **datos):
            publicar.anotar_pagina(video['id'], d, **datos)
        try:
            enlace = pasos[destino](bot, actor, video, marcar, real)
            if real:
                marcar(ok=True, enlace=enlace)
            salida[destino] = {'ok': True, 'texto': enlace}
        except Exception as error:
            salida[destino] = {'ok': False, 'texto': str(error).split('\n')[0][:200], 'intentado': destino not in publicar.faltan_en_pagina(video['id'])}
            if re.search(r'/checkpoint|/login', bot.page.url):
                salida[destino]['texto'] = 'Facebook pide verificar la cuenta. Entra desde el monitor.'
                break
    return salida


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('video')
    a.add_argument('--real', action='store_true')
    a = a.parse_args()
    try:
        video = next((v for v in publicar._leer(publicar.PESOS)['videos'] if v['id'] == a.video and Path(v['ruta']).is_file()), None)
        _exigir(video, 'Ese video no está en la lista de publicidad.')
        if publicar.faltan_en_pagina(a.video):
            with _pagina(a.real) as (bot, actor):
                r = {'destinos': publicar_en(bot, actor, video, a.real)}
        else:
            r = {'motivo': 'Este episodio ya salió en la página.'}
    except Exception as error:
        r = {'motivo': str(error).split('\n')[0][:300]}
    print(json.dumps(r, ensure_ascii=False))


if __name__ == '__main__':
    main()
