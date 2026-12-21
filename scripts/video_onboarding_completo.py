"""Videos de onboarding COMPLETOS (Percy 29-11-2026: «1a y 2a»). Del alta hasta que WhatsApp se abre y se escribe:
  taller_clientes   taller crea su cuenta → ficha → pedidos de clientes → «Escribirle por WhatsApp» → escribe y envía
  taller_personal   taller crea su cuenta → «Busco personal» → aviso publicado → busca en Personal → WhatsApp
  maquinista        maquinista crea su cuenta → oficio y zona → su ficha → aviso del taller → «Postular» → WhatsApp

    set VIDEO_TRABAJO=<carpeta temporal>      (copia de la BD y perfil de WhatsApp Web; nunca dentro del proyecto)
    python scripts\\video_onboarding_completo.py --numero 9XXXXXXXX --login          (abre WhatsApp Web para el QR)
    python scripts\\video_onboarding_completo.py --numero 9XXXXXXXX [--sin-wa] [taller_clientes taller_personal maquinista]

- Datos: COPIA de datos/chambatex.sqlite3 (pedidos y avisos reales del día). La BD local no se toca.
- Cuentas y fichas de prueba con el número de Percy (--numero): el WhatsApp del video le llega a él, a nadie más.
  Si una redirección lleva a OTRO número, se corta (nunca se escribe a un lead real).
- WhatsApp Web real (perfil propio en VIDEO_TRABAJO, no el del publicador de Hipertex): se oculta la lista de chats
  y los mensajes viejos; todo número de celular se tapa con «9•• ••• •••» (ChambaTex y WhatsApp).
- Servidor propio en :8101 con la copia; se cierra al terminar. Sin Telegram (TELEGRAM_TOKEN vacío).
Salida: datos/videos/chambatex_onb_<video>.mp4 y chambatex_onboarding_completo.mp4"""
import argparse
import base64
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_onboarding as audio  # noqa: E402
import videos_onboarding as vo  # noqa: E402
from video_onboarding_leads import DURA_WA, pantalla_wa  # noqa: E402  pantalla de WhatsApp de ejemplo (sin número)

vo.URL_PUBLICA = "www.chambatex.pe"  # Percy 01-12-2026: todo apunta a www.chambatex.pe
from playwright.sync_api import sync_playwright  # noqa: E402

R = vo.R
TRABAJO = Path(os.environ.get("VIDEO_TRABAJO") or (R / "datos" / "videos" / "_trabajo"))
BD = TRABAJO / "bd" / "chambatex.sqlite3"
PERFIL_WA = TRABAJO / "wa_perfil"
PUERTO = 8101
# Council 08-12-2026: celular de 390x540 escalado a 960 px de ancho (antes 390x844 a 720): el texto de la web se
# ve ~1,35 veces más grande en el video
VIEW_ALTO = 540
CLAVE = "Gamarra2026x"
CEL_PRUEBA = {"taller_clientes": "955000191", "maquinista": "955000193",
              # Claude 01-12-2026: videos de máquinas. Cuentas que se crean en el video y los 2 anuncios de ejemplo
              # (vende / busca comprar) con números de prueba: WhatsApp solo se abre hacia esos o hacia --numero
              "maq_compra": "955000186", "maq_venta": "955000187", "demo_vende": "955000188", "demo_compra": "955000189",
              "demo_luz": "955000185"}  # 08-12-2026: el Directorio solo muestra cuentas registradas: Luz tiene cuenta
DEMO_WA = {"51" + CEL_PRUEBA["demo_vende"], "51" + CEL_PRUEBA["demo_compra"], "51" + CEL_PRUEBA["demo_luz"]}  # el taller_personal usa el número de Percy
UA_PC = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/131.0.0.0 Safari/537.36")
NUMERO = ""

# Tapa celulares en cualquier texto de la página (también en campos) y marca el toque como en vo.TOQUE
TAPAR = r"""
(() => {
  const RE = /(\+?\s?51[\s-]?)?9\d{2}[\s-]?\d{3}[\s-]?\d{3}/g;
  const tapa = s => s.replace(RE, '9•• ••• •••');
  const recorre = raiz => {
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    let n; while ((n = w.nextNode())) { if (RE.test(n.nodeValue)) n.nodeValue = tapa(n.nodeValue); RE.lastIndex = 0; }
  };
  const css = `input[name=celular],input[name=username],input[type=tel]{-webkit-text-security:disc!important}`;
  const inicia = () => {
    if (!document.getElementById('vid-tapar')) { const s = document.createElement('style'); s.id = 'vid-tapar';
      s.textContent = css; document.head.appendChild(s); }
    recorre(document.body);
    new MutationObserver(ms => ms.forEach(m => { m.addedNodes.forEach(x => x.nodeType === 3
      ? (RE.test(x.nodeValue) && (x.nodeValue = tapa(x.nodeValue)), RE.lastIndex = 0) : x.nodeType === 1 && recorre(x));
      if (m.type === 'characterData' && RE.test(m.target.nodeValue)) m.target.nodeValue = tapa(m.target.nodeValue);
      RE.lastIndex = 0; })).observe(document.body, {childList: true, subtree: true, characterData: true});
  };
  if (document.body) inicia(); else document.addEventListener('DOMContentLoaded', inicia);
})();
"""

# WhatsApp Web: solo el chat abierto (sin lista de chats), sin mensajes viejos y con el número tapado.
# El cuadro de escribir NO se toca (WhatsApp lo maneja con su editor).
WA_LIMPIO = r"""
(() => {
  const RE = /(\+?\s?51[\s-]?)?9\d{2}[\s-]?\d{3}[\s-]?\d{3}/g;
  const tapa = raiz => { const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) { if (n.parentElement && n.parentElement.closest('[contenteditable]')) continue;
      if (RE.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(RE, '9•• ••• •••'); RE.lastIndex = 0; } };
  const css = `#side,#pane-side,header[data-testid=chatlist-header]{visibility:hidden!important}
    #main [role=row]:not([data-vid-nuevo]){opacity:0!important}`;  /* opacity: WhatsApp fuerza visibility:visible adentro */
  // hora del mensaje recién enviado (este minuto o el anterior): un mensaje igual de otro día no se muestra
  const minutos = () => { const d = new Date(), a = new Date(d - 60000);
    return [d, a].map(x => ':' + String(x.getMinutes()).padStart(2, '0')); };
  const paso = () => {
    if (!document.getElementById('vid-wa')) { const s = document.createElement('style'); s.id = 'vid-wa';
      s.textContent = css; (document.head || document.documentElement).appendChild(s); }
    const main = document.getElementById('main');
    if (main) {
      // solo el chat, a todo el ancho: se ocultan los hermanos de cada contenedor hasta #app (lista, barra lateral)
      let el = main;
      while (el && el.id !== 'app' && el.parentElement) {
        el.style.cssText += ';width:100%!important;max-width:100%!important;min-width:0!important;flex:1 1 100%!important;' +
                            'grid-column:1/-1!important;left:0!important';
        const padre = el.parentElement;
        [...padre.children].forEach(h => { if (h !== el) h.style.cssText += ';display:none!important'; });
        padre.style.cssText += ';grid-template-columns:100%!important;min-width:0!important';
        el = padre;
      }
      // cabecera: el nombre de la persona del ejemplo (no el de la cuenta que envía) y sin subtítulo
      const nombres = main.querySelectorAll('header span[dir=auto], header span[title]');
      if (nombres.length && window.__vidNombre) {
        if (nombres[0].textContent !== window.__vidNombre) nombres[0].textContent = window.__vidNombre;
        [...nombres].slice(1).forEach(s => s.style.cssText += ';display:none!important');
      }
      // del chat solo se ve el mensaje que se envía en el video (historial y avisos de WhatsApp, ocultos)
      if (window.__vidMensaje) {
        const m = minutos();
        main.querySelectorAll('[role=row]:not([data-vid-nuevo])').forEach(f => {
          const t = f.textContent;
          if (t.includes(window.__vidMensaje) && m.some(x => t.includes(x))) f.setAttribute('data-vid-nuevo', '1');
        });
      }
      tapa(main);
    }
    tapa(document.body);
  };
  setInterval(paso, 120);
})();
"""


# ---------------------------------------------------------------- base de datos y servidor

def preparar_bd():
    """Copia consistente de la BD local (API de respaldo de SQLite, sirve aunque esté abierta)."""
    BD.parent.mkdir(parents=True, exist_ok=True)
    for f in BD.parent.glob("chambatex.sqlite3*"):
        f.unlink()
    origen = sqlite3.connect(f"file:{R / 'datos' / 'chambatex.sqlite3'}?mode=ro", uri=True)
    destino = sqlite3.connect(BD)
    origen.backup(destino)
    destino.close()
    origen.close()
    os.environ["DATABASE_URL"] = f"sqlite:///{BD.as_posix()}"
    os.environ["TELEGRAM_TOKEN"] = ""
    os.environ["SITIO_URL"] = "https://www.chambatex.pe"  # enlaces de los mensajes: producción, nunca Vercel
    os.environ["TELEGRAM_CHAT_ID"] = ""


DEMO = """
from django.utils import timezone
from cuentas.models import Usuario
from directorio.models import Perfil, Zona, Especialidad, Prenda
from avisos.models import Aviso, PedidoVisto
from sitio.models import Configuracion
N = '{n}'
L = {lista!r} + [N]
Aviso.objects.filter(autor__celular__in=L).delete(); Perfil.objects.filter(dueno__celular__in=L).delete()
Usuario.objects.filter(celular__in=L).delete()
Perfil.objects.filter(whatsapp_anuncio=N).delete(); PedidoVisto.objects.filter(ref__startswith='video-').delete()
gam = Zona.objects.get(nombre='Gamarra'); lv = Zona.objects.get(nombre='La Victoria')
# 1) el cliente que busca taller (el «lead» del video 1): lo más nuevo de la lista
# la lista sale sin orden (annotate+Count ignora Meta.ordering, ver bitácora 29-11): en la COPIA se le da un id
# bajo para que salga entre los primeros
from django.db.models import Min
pk = (PedidoVisto.objects.aggregate(m=Min('pk'))['m'] or 2) - 1
if pk < 1:
    pk = PedidoVisto.objects.order_by('pk').values_list('pk', flat=True).first(); PedidoVisto.objects.filter(pk=pk).delete()
PedidoVisto.objects.create(pk=pk, ref='video-cliente', prendas='polos piqué', cantidad=300, zona=lv,
                           publicado=timezone.now(), whatsapp=N)
# 2) la maquinista que el taller encuentra en Personal (video 2): ficha sin dueño con el WhatsApp de su anuncio
ul = Usuario.objects.create_user('955000185', 'Luz Mamani', password='Demo-2026x')
ul.rol, ul.celular_verificado = 'maquinista', True
ul.save()
m = Perfil.objects.create(tipo='maquinista', nombre='Luz Mamani', dueno=ul, zona=gam, verificado=True,
                          especialidad=Especialidad.objects.get(slug='remalladora'),
                          descripcion='Remalladora con 6 años en polos y buzos. Disponible de lunes a sábado.')
m.prendas.set(Prenda.objects.filter(slug__in=['polos', 'buzos']))
m.otros_oficios.set(Especialidad.objects.filter(slug='rectista'))
c = Configuracion.actual()
# 3) máquinas (Claude 01-12-2026): una remalladora en venta y alguien que busca comprar una, con números de prueba
from datetime import timedelta
from directorio.models import TipoMaquina
rem = TipoMaquina.objects.get(slug='remalladora')
foto = ''
for t in Perfil.objects.filter(tipo='tienda', dueno__isnull=True, activo=True):
    for e in t.enlaces_vista:
        x = (e.get('texto') or '').lower()
        if e.get('img') and 'siruba' in x and 'remall' in x:
            foto = e['img']; break
    if foto:
        break
def demo(cel, nombre):
    u = Usuario.objects.create_user(cel, nombre, password='Demo-2026x')
    u.rol, u.celular_verificado = 'particular', True
    u.save()
    return u
vence = timezone.now() + timedelta(days=15)
Aviso.objects.create(autor=demo('955000188', 'Julio Ramos'), tipo='venta', categoria='maquina', tipo_maquina=rem, marca='Siruba',
                     estado_item='usada', titulo='Remalladora Siruba 4 hilos, operativa', zona=lv, precio=1300, foto=foto,
                     detalle='Motor ahorrador y mesa incluida. 2 años de uso, se puede probar en La Victoria.',
                     estado='activo', vence=vence)
Aviso.objects.create(autor=demo('955000189', 'Rosa Huamán'), tipo='compra', categoria='maquina', tipo_maquina=rem,
                     titulo='Busco remalladora 4 o 5 hilos usada', zona=gam, precio=1500,
                     detalle='Para mi taller de polos. Pago hasta S/ 1,500 si está operativa.', estado='activo', vence=vence)
print('DEMO', m.slug, c.nombre_sitio, 'foto' if foto else 'sin foto')
"""

PUBLICAR_AVISO_TALLER = """
from cuentas.models import Usuario
u = Usuario.objects.get(celular='{n}'); u.celular_verificado = True; u.save(update_fields=['celular_verificado'])
from avisos.models import Aviso
print('AVISO', list(Aviso.objects.filter(autor=u).values_list('pk', 'estado')))
"""


def puerto_ocupado(p):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", p)) == 0


def servidor():
    if puerto_ocupado(PUERTO):
        raise SystemExit(f"El puerto {PUERTO} ya está ocupado: no abro otro servidor encima.")
    log = open(TRABAJO / "servidor.log", "w", encoding="utf-8")
    proc = subprocess.Popen([str(R / ".venv/Scripts/python.exe"), "manage.py", "runserver", f"127.0.0.1:{PUERTO}",
                             "--noreload"], cwd=R, stdout=log, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/", timeout=3)
            return proc
        except Exception:
            if proc.poll() is not None:
                break
            time.sleep(1)
    cerrar(proc)
    raise SystemExit("El servidor de prueba no arrancó (ver servidor.log).")


def cerrar(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


# ---------------------------------------------------------------- grabación con dos pantallas (celular y WhatsApp)

class Grabacion(vo.Guion):
    """Un solo reloj y una sola lista de cuadros: primero el celular (ChambaTex) y, al abrir WhatsApp, su pantalla."""

    def __init__(self, pg, cdp, wa_ctx, sin_wa):
        super().__init__(pg)
        self.cdp, self.wa_ctx, self.sin_wa, self.cuadros = cdp, wa_ctx, sin_wa, []
        self.wa = None
        self.voces, self.efectos, self.fin_voz = [], [], 0.0  # voz en off y efectos, con el mismo reloj que los cuadros
        cdp.on("Page.screencastFrame", lambda p: self._cuadro(cdp, p))
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 780, "maxHeight": 1080})
        pg.on("framenavigated", lambda f: f == pg.main_frame and self.ev("whoosh"))

    def ahora(self):
        return time.monotonic() - self.t0

    def ev(self, nombre, t=None):
        self.efectos.append((self.ahora() if t is None else t, nombre))

    def sub(self, texto, voz=None):
        """Subtítulo + su voz en off. Si la frase anterior aún suena, espera a que termine (la pantalla queda quieta)."""
        falta = self.fin_voz - self.ahora()
        if falta > 0:
            self.pg.wait_for_timeout(int(falta * 1000))
        dur = audio.duracion_voz(voz or texto)  # se genera ANTES de marcar el tiempo: así queda sincronizada
        super().sub(texto)
        self.voces.append((self.ahora(), voz or texto))
        self.fin_voz = self.ahora() + dur + 0.25

    def fin(self):
        falta = self.fin_voz - self.ahora()
        if falta > 0:
            self.pg.wait_for_timeout(int(falta * 1000))
        super().fin()

    def toca(self, loc, antes=0.5, despues=1.0):
        loc = self.pg.locator(loc) if isinstance(loc, str) else loc
        loc.first.scroll_into_view_if_needed()
        self.espera(antes)
        self.ev("pop")
        loc.first.click()
        self.espera(despues)

    def escribe(self, sel, texto):
        t = self.ahora() + 0.15
        super().escribe(sel, texto)
        for i in range(0, len(texto), 2):  # clic de teclado suave mientras escribe
            self.ev("tecla", t + i * 0.085)

    def _cuadro(self, cdp, params):
        self.cuadros.append((time.monotonic() - self.t0, params["data"]))
        try:
            cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
        except Exception:
            pass

    def detener(self):
        for c in (self.cdp, getattr(self, "cdp_wa", None)):
            try:
                c and c.send("Page.stopScreencast")
            except Exception:
                pass

    def destino_wa(self, boton):
        """Toca el botón de WhatsApp de ChambaTex y devuelve (número, texto) del wa.me al que redirige."""
        capturado = {}

        def contactar(route):
            resp = route.fetch(max_redirects=0)
            destino = resp.headers.get("location", "")
            if "wa.me/" in destino or "whatsapp.com" in destino:
                u = urlparse(destino)
                capturado["numero"] = (u.path.strip("/") or (parse_qs(u.query).get("phone") or [""])[0])
                capturado["texto"] = (parse_qs(u.query).get("text") or [""])[0]
                route.fulfill(status=204, body="")
            else:
                route.fulfill(response=resp)
        self.pg.route(f"{vo.B}/contactar/**", contactar)
        self.pg.evaluate("document.querySelectorAll('form[target],a[target]').forEach(e=>e.removeAttribute('target'))")
        boton.scroll_into_view_if_needed()
        self.espera(0.25)
        self.ev("pop")
        boton.click(no_wait_after=True)  # el 204 deja la página donde está: no hay navegación que esperar
        for _ in range(50):
            if capturado:
                break
            self.pg.wait_for_timeout(100)
        self.pg.unroute(f"{vo.B}/contactar/**")
        if not capturado:
            # ChambaTex no mandó a WhatsApp (cupo, ficha incompleta…): se ve el mensaje y se corta el video
            raise RuntimeError("El botón no llevó a WhatsApp: " + self.pg.url)
        if capturado["numero"] != "51" + NUMERO and capturado["numero"] not in DEMO_WA:
            raise RuntimeError("WhatsApp iba a OTRO número: se corta para no escribirle a un lead real.")
        return capturado["texto"]

    def abrir_whatsapp(self, texto, agrega, nombre, respuesta="¡Hola! Sí, claro. ¿Cuándo hablamos? 👍"):
        """Abre el chat en WhatsApp Web con el texto que puso ChambaTex, escribe lo que agrega la persona y envía."""
        if self.sin_wa:
            # Claude 01-12-2026: sin WhatsApp Web real (sin QR ni mensajes de verdad): la pantalla de ejemplo animada
            # escribe el mensaje que arma ChambaTex + lo que agrega la persona, y lo envía (✓✓). Con voz y efectos.
            # Percy 01-12-2026: «tiempo muerto de ~5 s entre el clic y responder»: WhatsApp se abre apenas se toca
            # (sin esperar a que acabe la voz), «Abriendo…» dura 0,35 s y el mensaje empieza a escribirse a los 0,5 s
            html = pantalla_wa(nombre, (texto + " " + agrega).strip()).replace("},800);", "},350);").replace("},1050);", "},500);")
            self.pg.set_content(html)
            self.ev("whoosh")
            self.ev("ding", self.ahora() + 0.3)
            self.sub("WhatsApp se abre con el mensaje\nlisto, sin buscar el número", voz="¡Pum! WhatsApp, con el mensaje listo.")
            t = self.ahora()
            for i in range(0, 44, 2):  # teclas mientras se escribe solo (~1,05 a 2,9 s de la animación)
                self.ev("tecla", t + 0.5 + i * 0.042)
            self.ev("kaching", t + 2.75)
            self.espera(2.5)
            self.sub("…y lo envías. ¡Así de simple!", voz="¡Y lo envías! Así de simple.")
            # Percy 01-12-2026: «al final cortas y dejas sin final»: el lead escribe y responde; el video cierra con el
            # contacto hecho, no con el mensaje recién enviado
            self.espera(1.0)
            self.pg.evaluate("() => { const e = document.querySelector('header > div:nth-child(2) > div'); if (e) e.textContent = 'escribiendo…' }")
            self.espera(1.3)
            self.pg.evaluate("""r => {
                const e = document.querySelector('header > div:nth-child(2) > div'); if (e) e.textContent = 'en línea';
                const b = document.createElement('div'); b.className = 'burbuja';
                b.style.cssText = 'align-self:flex-start;background:#202c33;border-radius:2px 10px 10px 10px';
                b.appendChild(document.createTextNode(r));
                const m = document.createElement('span'); m.className = 'meta'; m.textContent = 'ahora'; b.appendChild(m);
                document.querySelector('main').appendChild(b); setTimeout(() => b.classList.add('ya'), 30);
            }""", respuesta)
            self.ev("ding")
            self.sub("¡Y te responde al toque!", voz="¡Y te responde al toque!")
            self.espera(2.6)
            return
        wa = self.wa_ctx.pages[0] if self.wa_ctx.pages else self.wa_ctx.new_page()
        self.wa = wa
        caja = wa.locator("#main footer div[contenteditable=true]").first
        for intento in range(3):  # WhatsApp Web a veces no abre el chat a la primera: se vuelve a cargar
            wa.goto(f"https://web.whatsapp.com/send?phone=51{NUMERO}&text={quote(texto)}", wait_until="domcontentloaded")
            try:
                caja.wait_for(state="visible", timeout=60000)
                break
            except Exception:
                wa.screenshot(path=str(TRABAJO / f"error_whatsapp_{intento}.png"))
                if intento == 2:
                    raise
        wa.evaluate("n => { window.__vidNombre = n }", nombre)
        wa.wait_for_timeout(1500)  # que el historial se marque y se oculte antes de pasar a esta pantalla
        # cambia de pantalla: deja de grabar el celular y graba WhatsApp (el primer cuadro sale al empezar)
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        self.cdp_wa = self.wa_ctx.new_cdp_session(wa)
        self.cdp_wa.on("Page.screencastFrame", lambda p: self._cuadro(self.cdp_wa, p))
        self.cdp_wa.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 780, "maxHeight": 1080})
        self.ev("whoosh")
        self.ev("ding", self.ahora() + 0.3)
        self.sub("WhatsApp se abre con el mensaje\nlisto, sin buscar el número",
                 voz="¡Pum! Se abre WhatsApp con el mensaje listo. Sin buscar el número.")
        self.espera(1.0)
        caja.click()
        wa.keyboard.press("Control+End")
        self.sub("Agregas lo tuyo…", voz="Agregas lo tuyo...")
        t = self.ahora()
        caja.press_sequentially(" " + agrega, delay=70)
        for i in range(0, len(agrega), 2):
            self.ev("tecla", t + i * 0.07)
        self.espera(0.6)
        self.sub("…y lo envías. ¡Así de simple!", voz="¡Y lo envías! Así de simple.")
        wa.evaluate("m => { window.__vidMensaje = m }", agrega[:30])
        self.ev("kaching")
        wa.keyboard.press("Enter")
        try:  # que se vea el mensaje enviado (con su hora de hoy)
            wa.locator("#main [role=row][data-vid-nuevo]").first.wait_for(state="visible", timeout=8000)
        except Exception:
            print("  ojo: no vi el mensaje enviado en el chat")
        self.espera(2.4)


def nuevo_wa_ctx(p, headless=True):
    PERFIL_WA.mkdir(parents=True, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(str(PERFIL_WA), headless=headless, user_agent=UA_PC,
                                               viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                               locale="es-PE")
    ctx.add_init_script(WA_LIMPIO)
    return ctx


def login_wa():
    """Abre WhatsApp Web en una ventana para escanear el QR; espera hasta 5 min a que entre y la cierra."""
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(PERFIL_WA), headless=False, user_agent=UA_PC,
                                                   viewport={"width": 1100, "height": 900}, locale="es-PE")
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto("https://web.whatsapp.com/")
        try:
            pg.locator("#side, #pane-side").first.wait_for(timeout=300000)
            pg.wait_for_timeout(8000)  # que termine de sincronizar
            print("WhatsApp Web: sesión lista")
        finally:
            ctx.close()


def grabar(nombre, p, wa_ctx, sin_wa):
    carpeta = vo.TMP / nombre
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True)
    b = p.chromium.launch(args=["--lang=es-PE"])
    ctx = b.new_context(viewport={"width": 390, "height": VIEW_ALTO}, device_scale_factor=2, is_mobile=True,
                        has_touch=False, locale="es-PE", color_scheme="light")
    ctx.add_init_script(vo.TOQUE)
    ctx.add_init_script(TAPAR)
    # Percy 08-12-2026 + council: el aviso flotante tapaba la lista y decía otra cosa que el subtítulo: no se graba
    ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');"
                        "s.textContent='.toasts{display:none!important}';document.head.appendChild(s)})")
    ctx.route("https://*.facebook.com/**", lambda r: r.abort())
    pg = ctx.new_page()
    g = Grabacion(pg, ctx.new_cdp_session(pg), wa_ctx, sin_wa)
    try:
        VIDEOS[nombre][2](g)
        g.espera(0.4)
        g.fin()
    except Exception:
        pg.screenshot(path=str(TRABAJO / f"error_{nombre}.png"))
        raise
    finally:
        g.detener()
        ctx.close()
        b.close()
    import io
    from PIL import Image
    lineas = ["ffconcat version 1.0"]
    for i, (t, data) in enumerate(g.cuadros):
        f = carpeta / f"c{i:05d}.jpg"
        crudo = base64.b64decode(data)
        img = Image.open(io.BytesIO(crudo))
        if img.size != (780, VIEW_ALTO * 2):  # WhatsApp Web llega a 600 px: mismo tamaño que el celular o ffmpeg lo descarta
            img.convert("RGB").resize((780, VIEW_ALTO * 2), Image.LANCZOS).save(f, quality=92)
        else:
            f.write_bytes(crudo)
        # el último cuadro dura hasta que termina la grabación (la pantalla quieta no manda cuadros nuevos: antes
        # duraba 0,6 s fijos y se perdía el final, p. ej. «¡Y te responde al toque!»)
        fin_g = g.subs[-1][1] if g.subs and g.subs[-1][1] else t + 0.6
        dur = (g.cuadros[i + 1][0] - t) if i + 1 < len(g.cuadros) else max(0.6, fin_g - t + 0.4)
        lineas += [f"file '{f.as_posix()}'", f"duration {max(dur, 0.001):.3f}"]
    lineas.append(f"file '{(carpeta / f'c{len(g.cuadros) - 1:05d}.jpg').as_posix()}'")
    lista = carpeta / "cuadros.txt"
    lista.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return lista, g, (g.cuadros[0][0] if g.cuadros else 0.0)


# ---------------------------------------------------------------- pasos comunes

def crear_cuenta(g, celular, sub_rol, valor_rol, nombre):
    pg = g.pg
    pg.goto(vo.B + "/cuenta/crear-cuenta/", wait_until="networkidle")
    g.sub(f"Entra a {vo.URL_PUBLICA}\ny crea tu cuenta gratis", voz="Entra a Chamba Tex, y crea tu cuenta gratis.")
    g.espera(1.6)
    g.sub("Solo tu celular y una contraseña")
    g.escribe("input[name=celular]", celular)
    g.escribe("input[name=clave]", CLAVE)
    g.toca("label:has(input[name=acepto])", antes=0.3, despues=0.5)
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_url("**/bienvenida/**")
    pg.wait_for_load_state("networkidle")
    g.sub(sub_rol)
    g.espera(1.6)
    g.toca(f"label[for=rol-{valor_rol}]", despues=1.2)
    g.escribe("input[name=nombre]", nombre)
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_load_state("networkidle")


def cierra_aviso(g):
    """El aviso flotante («¡Listo, …!») ya se leyó: se cierra como lo haría la persona."""
    x = g.pg.locator(".toasts .toast button").first
    if x.count() and x.is_visible():
        g.toca(x, antes=0.2, despues=0.5)


def elige(g, sel, texto):
    campo = g.pg.locator(sel).first
    campo.scroll_into_view_if_needed()
    g.espera(0.4)
    campo.select_option(label=texto)
    g.espera(0.7)


def marca(g, nombre_campo, texto):
    g.toca(g.pg.locator(f"label:has(input[name={nombre_campo}])").filter(has_text=texto), antes=0.3, despues=0.4)


# ---------------------------------------------------------------- los tres videos

def video_taller_clientes(g):
    pg = g.pg
    crear_cuenta(g, CEL_PRUEBA["taller_clientes"], "Elige «Tengo un taller»\ny escribe su nombre",
                 "taller", "Confecciones Rosita")
    g.sub("Paso 3: tu distrito y qué haces.\nCon eso ya sales en las búsquedas")
    g.espera(1.4)
    elige(g, "select[name=zona]", "La Victoria")
    g.escribe("textarea[name=descripcion]", "Confeccionamos polos y casacas, desde 300 prendas.")
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_load_state("networkidle")
    g.sub("¡Listo! Aquí están los pedidos\nde clientes que buscan taller")
    g.espera(2.6)
    cierra_aviso(g)
    pedido = pg.locator("li.pedido").filter(has_text=re.compile("polos piqu", re.I)).first
    pedido.scroll_into_view_if_needed()
    pg.mouse.wheel(0, 140)
    g.sub("Este cliente busca taller para\n300 polos piqué en La Victoria")
    g.espera(3.0)
    # Claude 08-12-2026: desde el 06-12 la lista solo muestra la portada; el botón está en la página del pedido
    enlace = pedido.locator("a").first
    enlace.evaluate("e => e.scrollIntoView({block: 'center'})")
    g.toca(enlace, despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("Ves el pedido completo")
    g.espera(1.6)
    boton = pg.locator("form[action*='/contactar/pedido/']:not([action*='publicacion']):not([action*='invitar']) button:visible").first
    boton.evaluate("e => e.scrollIntoView({block: \'center\'})")
    g.sub("Toca «Escribirle»:\nse abre su WhatsApp")
    g.espera(1.5)
    texto = g.destino_wa(boton)
    g.abrir_whatsapp(texto, "Podemos entregarlos en 2 semanas. ¿Le paso precio y muestras?", "María · cliente",
                     "¡Hola! Sí, todavía lo necesito. Pásame precio y muestras 🙌")


def video_taller_personal(g):
    pg = g.pg
    crear_cuenta(g, NUMERO, "Elige «Tengo un taller y necesito\npersonal ya» y escribe su nombre",
                 "taller_personal", "Textil Rosa")
    g.sub("Escribe a quién buscas,\nel distrito y algo más")
    g.espera(1.4)
    g.escribe("input[name=titulo]", "Busco remalladora para polos")
    elige(g, "select[name=zona]", "San Juan de Lurigancho")
    g.escribe("textarea[name=detalle]", "Destajo, de lunes a sábado.")
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_load_state("networkidle")
    g.sub("Confirmas tu celular una sola vez\npor WhatsApp y tu aviso se publica solo")
    g.espera(3.2)
    vo.shell(PUBLICAR_AVISO_TALLER.format(n=NUMERO))
    pg.goto(vo.B + "/avisos/?mios=1", wait_until="networkidle")
    g.sub("¡Publicado! Los maquinistas\nlo ven y te escriben")
    g.espera(2.8)
    pg.goto(vo.B + "/maquinistas/?especialidad=remalladora&zona=gamarra", wait_until="networkidle")
    g.sub("Y tú también los buscas: en «Personal»\nfiltra por oficio y zona")
    g.espera(2.4)
    # la tarjeta (su enlace dice «Luz Mamani»), no otro enlace a la misma ficha que el buscador de arriba tapa
    ficha = pg.locator("main a.card-denim[href*='luz-mamani'], main a[href*='/maquinistas/luz-mamani']:has-text('Luz Mamani')").first
    ficha.scroll_into_view_if_needed()
    pg.mouse.wheel(0, 120)
    g.espera(1.6)
    ficha.evaluate("e => e.scrollIntoView({block: 'center'})")  # que el buscador fijo de arriba no la tape al tocar
    g.espera(0.3)
    g.toca(ficha, despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("Mira su oficio, zona y experiencia")
    g.espera(2.4)
    boton = pg.locator("form[action*='/contactar/ficha/'] button:visible").first
    boton.evaluate("e => e.scrollIntoView({block: \'center\'})")
    g.sub("Toca «Ofrecerle trabajo»:\nse abre su WhatsApp")
    g.espera(1.5)
    texto = g.destino_wa(boton)
    g.abrir_whatsapp(texto, "¿Puede venir a hacer una prueba el lunes a las 9?", "Luz Mamani · remalladora",
                     "Buenas, sí puedo. El lunes a las 9 estoy ahí 👍")


def video_maquinista(g):
    pg = g.pg
    crear_cuenta(g, CEL_PRUEBA["maquinista"], "Elige «Soy maquinista, muestrista\nu otro oficio» y pon tu nombre",
                 "personal", "Carmen Quispe")
    g.sub("Paso 3: tu oficio, qué prendas\nsabes hacer y tu distrito")
    g.espera(1.4)
    elige(g, "select[name=especialidad]", "Remalladora")
    marca(g, "otros_oficios", "Rectista")
    marca(g, "prendas", "Polos")
    elige(g, "select[name=zona]", "Ate")
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_load_state("networkidle")
    g.sub("¡Listo! Ya te encuentran\nlos talleres")
    g.espera(2.6)
    cierra_aviso(g)
    pg.goto(vo.B + "/avisos/?tipo=personal", wait_until="networkidle")
    g.sub("Estos talleres buscan personal:\noficio, zona y pago a la vista")
    g.espera(2.0)
    aviso = pg.locator("main a[href^='/avisos/']").filter(has_text="Busco remalladora para polos").first
    aviso.scroll_into_view_if_needed()
    pg.mouse.wheel(0, 100)
    g.espera(1.4)
    g.toca(aviso, despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("Lee qué buscan y cómo pagan")
    g.espera(2.4)
    boton = pg.locator("form[action*='/contactar/aviso/'] button:visible").first
    boton.evaluate("e => e.scrollIntoView({block: \'center\'})")
    g.sub("Toca «WhatsApp» para postular")
    g.espera(1.5)
    texto = g.destino_wa(boton)
    g.abrir_whatsapp(texto, "Tengo 5 años en remalle de polos y vivo cerca. ¿Cuándo puedo ir?", "Textil Rosa",
                     "¡Hola Carmen! Ven mañana a las 8 para una prueba 👍")


def video_maquinas_compra(g):
    pg = g.pg
    crear_cuenta(g, CEL_PRUEBA["maq_compra"], "Elige «Compro o vendo»\ny escribe tu nombre", "compro_vendo", "Pedro Salas")
    g.sub("¿Solo quieres comprar?\nToca «Lo hago después»")
    g.espera(1.0)
    g.toca("main a:has-text('Lo hago después')", despues=0.3)
    pg.wait_for_load_state("networkidle")
    cierra_aviso(g)
    saltar = pg.locator("#tour-chambatex[open] [data-tour-saltar]:visible")  # la guía de bienvenida de la portada
    if saltar.count():
        g.toca(saltar.first, antes=0.6, despues=0.5)
    atajo = pg.locator("main a.p-maquina, main a.atajo-maquina")
    g.sub("En la portada toca «Busco máquina»")
    g.espera(0.9)
    if atajo.count():
        g.toca(atajo, despues=0.3)
    else:
        pg.goto(vo.B + "/maquinas/")
    pg.wait_for_load_state("networkidle")
    g.sub("Máquinas en venta en todo el Perú,\ncon foto, precio y zona")
    g.espera(2.0)
    g.sub("Escribe la que buscas")
    g.escribe("main input[name=q]", "remalladora siruba")
    g.ev("pop")
    pg.locator("main input[name=q]").first.press("Enter")
    pg.wait_for_load_state("networkidle")
    tarjeta = pg.locator("main a[href^='/avisos/']").filter(has_text="Remalladora Siruba 4 hilos").first
    tarjeta.evaluate("e => e.scrollIntoView({block: 'center'})")
    g.sub("Esta está a S/ 1,300.00 en La Victoria:\ntócala para ver el detalle")
    g.espera(2.0)
    g.toca(tarjeta, despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("Usada, operativa, con mesa\ny se puede probar")
    g.espera(2.0)
    boton = pg.locator("form[action*='/contactar/aviso/'] button:visible").first
    boton.evaluate("e => e.scrollIntoView({block: \'center\'})")
    g.sub("Toca «WhatsApp» para escribirle\nal vendedor")
    g.espera(1.5)
    texto = g.destino_wa(boton)
    g.abrir_whatsapp(texto, "¿Mañana a las 10 puedo ir a probarla?", "Julio · vende remalladora",
                     "Sí, sigue disponible. Mañana a las 10 te espero 👍")


def video_maquinas_venta(g):
    pg = g.pg
    crear_cuenta(g, CEL_PRUEBA["maq_venta"], "Elige «Compro o vendo»\ny escribe tu nombre", "compro_vendo", "Jorge Lima")
    g.sub("Paso 3: publica tu máquina.\nMarca «Vendo» y qué máquina es")
    g.espera(1.2)
    marca(g, "tipo", "Vendo")
    elige(g, "select[name=tipo_maquina]", "Remalladora")
    g.escribe("input[name=marca]", "Juki")
    marca(g, "estado_item", "Usada")
    g.escribe("input[name=titulo]", "Remalladora Juki 5 hilos, operativa")
    g.sub("Distrito, precio y un detalle.\nTu número no se publica")
    elige(g, "select[name=zona]", "Comas")
    g.escribe("input[name=precio]", "1500")
    g.escribe("textarea[name=detalle]", "Con mesa y motor ahorrador. 3 años de uso.")
    g.toca("main form button[type=submit]", despues=0.3)
    pg.wait_for_load_state("networkidle")
    g.sub("Confirmas tu celular una sola vez\npor WhatsApp y tu aviso se publica solo")
    g.espera(2.6)
    vo.shell(PUBLICAR_AVISO_TALLER.format(n=CEL_PRUEBA["maq_venta"]))
    pg.goto(vo.B + "/avisos/?mios=1", wait_until="networkidle")
    g.sub("¡Publicado! Ya sale en «Máquinas»\ny te escriben los que buscan")
    g.espera(2.4)
    pg.goto(vo.B + "/maquinas/?ver=compra", wait_until="networkidle")
    g.sub("Y en «Buscan comprar» ves\nquién quiere una máquina")
    g.espera(2.2)
    tarjeta = pg.locator("main a[href^='/avisos/']").filter(has_text="Busco remalladora 4 o 5 hilos").first
    tarjeta.evaluate("e => e.scrollIntoView({block: 'center'})")
    g.espera(0.8)
    g.toca(tarjeta, despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("Busca una remalladora para su taller.\nPaga hasta S/ 1,500.00")
    g.espera(2.0)
    boton = pg.locator("form[action*='/contactar/aviso/'] button:visible").first
    boton.evaluate("e => e.scrollIntoView({block: \'center\'})")
    g.sub("Toca «WhatsApp» y ofrécele la tuya")
    g.espera(1.5)
    texto = g.destino_wa(boton)
    g.abrir_whatsapp(texto, "Tengo una Juki 5 hilos a S/ 1,500, operativa. ¿Te paso fotos?", "Rosa · busca remalladora",
                     "¡Hola! Sí, pásame fotos por favor 🙌")


VIDEOS = {
    "taller_clientes": ("¿Tienes un taller?", "Así consigues clientes\ny les escribes", video_taller_clientes,
                        "Nuevos pedidos de clientes\ncada día."),
    "taller_personal": ("¿Tu taller necesita\npersonal?", "Así lo publicas\ny lo encuentras", video_taller_personal,
                        "Publica tu aviso gratis\ny busca maquinistas."),
    "maquinista": ("¿Eres maquinista\no muestrista?", "Así consigues chamba\nen ChambaTex", video_maquinista,
                   "Talleres que buscan personal\ncada día. Gratis."),
    "maquinas_compra": ("¿Buscas una máquina\nde coser?", "Así la encuentras\ny le escribes al vendedor",
                        video_maquinas_compra, "Máquinas en venta\ncada día. Gratis."),
    "maquinas_venta": ("¿Vendes tu máquina?", "Así la publicas y le\nescribes a quien la busca",
                       video_maquinas_venta, "Publica tu máquina gratis\ny véndela rápido."),
}


# Eslogan (Percy 01-12-2026: «ChambaTex, solo los conecta, algo así»): ChambaTex solo conecta, el trato es de ellos
LEMA = "ChambaTex te conecta.\nTú cierras el trato."
LEMA_VOZ = "Chamba Tex te conecta. ¡Tú cierras el trato!"

# voz de la portada (gancho) y del cierre (llamado a la acción)
GANCHO = {"taller_clientes": "¿Tienes un taller y te faltan pedidos? ¡Mira cómo consigues clientes, paso a paso!",
          "taller_personal": "¿Tu taller necesita personal ya? ¡Mira cómo lo encuentras, paso a paso!",
          "maquinista": "¿Eres maquinista y buscas chamba? ¡Mira cómo la consigues, paso a paso!",
          "maquinas_compra": "¿Buscas una máquina de coser? ¡Mira cómo la encuentras, paso a paso!",
          "maquinas_venta": "¿Quieres vender tu máquina? ¡Mira cómo la publicas gratis, paso a paso!"}
CIERRE = {"taller_clientes": "Crea tu cuenta gratis en Chamba Tex, y consigue clientes hoy.",
          "taller_personal": "Publica tu aviso gratis en Chamba Tex, y encuentra personal hoy.",
          "maquinista": "Crea tu cuenta gratis en Chamba Tex, y consigue chamba hoy.",
          "maquinas_compra": "Entra gratis a Chamba Tex, y encuentra tu máquina hoy.",
          "maquinas_venta": "Publica gratis en Chamba Tex, y vende tu máquina hoy."}


def armar(nombre, crudo, g, t_primero):
    """Como vo.armar (subtítulo arriba, pantalla al centro, portada y cierre), con portada y cierre del largo de su
    voz, y luego la pista de sonido: voz en off, efectos de cada toque/pantalla y música (audio_onboarding)."""
    titulo, subtitulo, _, cierre = VIDEOS[nombre]
    clave = f"onb_{nombre}"
    subs = [[a - t_primero, b_ - t_primero, x] for a, b_, x in g.subs]
    inicio = max(0.0, subs[0][0] - 0.3)
    fin = subs[-1][1] + 0.3
    ancho = 960
    alto = round(ancho * VIEW_ALTO / 390 / 2) * 2
    y_cel = 430
    partes = []
    for i, (a, b_, texto) in enumerate(subs):
        largo = max(len(x) for x in texto.split("\n"))  # mismo tamaño en las 2 líneas; baja solo si no entra
        tam = 58 if largo <= 34 else max(44, int(58 * 34 / largo))
        for k, linea in enumerate(texto.split("\n")):  # una línea por drawtext: cada una centrada (regla de Percy)
            f = vo.txt(f"{clave}_s{i}_{k}", linea)
            partes.append(f"drawtext=fontfile='{vo.FUENTE}':textfile='{f}':fontsize={tam}:fontcolor=white:"
                          f"x=(w-text_w)/2:y={250 + k * 74}:enable='between(t,{a - inicio:.2f},{b_ - inicio:.2f})'")
    filtro = (f"[0:v]trim=start={inicio:.2f}:end={fin:.2f},setpts=PTS-STARTPTS,fps=30,scale={ancho}:{alto}:flags=lanczos[cel];"
              f"color=c={vo.AZUL}:s=1080x1920:r=30[fondo];"
              f"[fondo][cel]overlay=x=(W-w)/2:y={y_cel}:shortest=1,"
              f"drawbox=x=(iw-{ancho})/2-6:y={y_cel - 6}:w={ancho + 12}:h={alto + 12}:color=white@0.25:t=6,"
              + ",".join(partes) + "[v]")
    cuerpo = vo.TMP / f"{clave}_cuerpo.mp4"
    vo.ff("-f", "concat", "-safe", "0", "-i", str(crudo), "-filter_complex", filtro, "-map", "[v]", "-c:v", "libx264",
          "-pix_fmt", "yuv420p", "-crf", "20", "-r", "30", str(cuerpo))
    d_intro = round(max(3.0, audio.duracion_voz(GANCHO[nombre]) + 0.9), 1)
    voz_cierre = CIERRE[nombre] + " " + LEMA_VOZ
    d_outro = round(max(5.0, audio.duracion_voz(voz_cierre) + 2.6), 1)  # la música baja en 2,5 s tras la voz
    intro = vo.tarjeta(f"{clave}_intro", titulo, subtitulo, d_intro)
    outro = vo.tarjeta(f"{clave}_outro", "Crea tu cuenta gratis", cierre, d_outro, final=True, lema=LEMA)
    lista = vo.TMP / f"{clave}_lista.txt"
    lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in (intro, cuerpo, outro)), encoding="utf-8")
    mudo = vo.TMP / f"{clave}_mudo.mp4"
    vo.ff("-f", "concat", "-safe", "0", "-i", str(lista), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", str(mudo))

    # sonido: el reloj de la grabación pasa al del video final (portada + recorte del cuerpo). Con las duraciones
    # REALES de cada parte: si el audio se calcula más largo que el video, -shortest cortaba la voz del cierre
    def dura(f):
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(f)], capture_output=True, text=True).stdout.strip())
    d_intro, d_cuerpo, d_outro = dura(intro), dura(cuerpo), dura(outro)
    a_video = lambda t: d_intro + (t - t_primero) - inicio
    voces = [(0.25, GANCHO[nombre])]
    voces += [(a_video(t), texto) for t, texto in g.voces]
    voces.append((d_intro + d_cuerpo + 0.35, voz_cierre))
    efectos = [(0.0, "ding"), (d_intro - 1.0, "riser"), (d_intro, "boom")]
    efectos += [(a_video(t), n) for t, n in g.efectos if 0 <= a_video(t) - d_intro <= d_cuerpo]
    efectos += [(d_intro + d_cuerpo, "boom"), (d_intro + d_cuerpo + 0.15, "kaching")]
    final = vo.OUT / f"chambatex_{clave}.mp4"
    audio.mezclar(mudo, final, voces, efectos, d_intro + d_cuerpo + d_outro, vo.TMP)
    return final


def main():
    global NUMERO
    ap = argparse.ArgumentParser()
    ap.add_argument("--numero", required=True)
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--sin-wa", action="store_true", help="prueba sin WhatsApp Web (no envía nada)")
    ap.add_argument("videos", nargs="*")
    a = ap.parse_args()
    NUMERO = re.sub(r"\D", "", a.numero)
    if len(NUMERO) != 9 or not NUMERO.startswith("9"):
        raise SystemExit("El número debe tener 9 dígitos y empezar con 9.")
    TRABAJO.mkdir(parents=True, exist_ok=True)
    if a.login:
        login_wa()
        return
    vo.B = f"http://127.0.0.1:{PUERTO}"
    preparar_bd()
    print(vo.shell(DEMO.format(n=NUMERO, lista=list(CEL_PRUEBA.values()))).splitlines()[-1:])
    vo.TMP.mkdir(parents=True, exist_ok=True)
    proc = servidor()
    hechos = []
    try:
        with sync_playwright() as p:
            wa_ctx = None if a.sin_wa else nuevo_wa_ctx(p)
            try:
                orden = a.videos or list(VIDEOS)
                if "maquinista" in orden and "taller_personal" not in orden:
                    raise SystemExit("El video de maquinista postula al aviso que publica taller_personal: grábalos juntos.")
                orden = sorted(orden, key=list(VIDEOS).index)
                for nombre in orden:
                    crudo, g, t0 = grabar(nombre, p, wa_ctx, a.sin_wa)
                    hechos.append(armar(nombre, crudo, g, t0))
                    print(nombre, "->", hechos[-1])
            finally:
                wa_ctx and wa_ctx.close()
    finally:
        cerrar(proc)
    if len(hechos) == len(VIDEOS):
        lista = vo.TMP / "onb_completo.txt"
        lista.write_text("".join(f"file '{h.as_posix()}'\n" for h in hechos), encoding="utf-8")
        final = vo.OUT / "chambatex_onboarding_completo.mp4"
        vo.ff("-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", "-movflags", "+faststart", str(final))
        print("completo ->", final)
    json.dump([str(h) for h in hechos], open(TRABAJO / "hechos.json", "w"))


if __name__ == "__main__":
    main()
