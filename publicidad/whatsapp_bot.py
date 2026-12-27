"""Automatizacion de WhatsApp Web con Playwright: leer grupos y publicar anuncios.

Usa el perfil que ya tiene la sesion abierta en hipertex-avisos (perfiles/whatsapp).
No se une a grupos: si el enlace no esta unido, avisa y sigue. Los chats que se
abren quedan marcados como leidos (WhatsApp no permite leer sin marcarlos).
"""

from __future__ import annotations

import os
import random
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from limpiar_metadata import limpiar

RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from chrome_perfil import CACHE_MAX_BYTES, limpiar_cache, preparar_perfil

PERFIL_WA = Path(
    os.environ.get("CHAMBATEX_WA_PROFILE")
    or (RAIZ.parent / "perfiles" / "whatsapp_web")
)
WA_URL = "https://web.whatsapp.com/"
PUERTO_CDP = int(os.environ.get("CHAMBATEX_WA_CDP", "9222"))
CDP = f"http://127.0.0.1:{PUERTO_CDP}"
# Solo el perfil que comparten monitor, cola y Telegram usa el puerto CDP.
PERFIL_COMPARTIDO = PERFIL_WA.name.lower() == "whatsapp_web"
LOGS = RAIZ / "logs"

SEL_LISTA = ["#pane-side", '[data-testid="chat-list"]', 'div[aria-label="Lista de chats"]']
SEL_BUSCAR = [
    'input[role="textbox"][data-tab="3"]',
    'input[aria-label*="Buscar un chat"]',
    'input[aria-label*="Search or start"]',
    '#side input[role="textbox"]',
    'div[contenteditable="true"][data-tab="3"]',
    '#side div[contenteditable="true"]',
    'div[role="search"] div[contenteditable="true"]',
]
SEL_RESULTADO = [
    '#pane-side div[role="listitem"]',
    '#pane-side div[role="row"]',
    '#pane-side div[tabindex="-1"]',
]
SEL_CAJA = [
    'footer div[role="textbox"][contenteditable="true"]',
    'div[role="textbox"][contenteditable="true"][data-tab="10"]',
    'div[role="textbox"][contenteditable="true"]',
    'footer div[contenteditable="true"]',
]
SEL_CAPTION = [
    # vista previa de "Fotos y videos" (2026-11): su caja se llama "Escribe un mensaje"; la del chat es
    # "Escribir un mensaje para el grupo ...", así que el nombre exacto no se confunde con ella
    'div[contenteditable="true"][role="textbox"][aria-label="Escribe un mensaje"]',
    'div[contenteditable="true"][role="textbox"][aria-label="Añade un comentario"]',
    'div[contenteditable="true"][role="textbox"][aria-label="Type a message"]',
    'div[contenteditable="true"][role="textbox"][aria-label="Add a caption"]',
    'div[role="dialog"] div[role="textbox"][contenteditable="true"]',
    'div[role="dialog"] div[contenteditable="true"]',
]
SEL_ADJUNTAR = [
    'div[title="Adjuntar"]',
    'span[data-testid="attach"]',
    'button[aria-label*="Adjuntar"]',
    'button[aria-label*="Attach"]',
    '[data-icon="attach-menu-plus"]',
]
SEL_ENVIAR = [
    'div[role="dialog"] span[data-testid="send"]',
    'div[role="dialog"] div[role="button"][aria-label*="Enviar"]',
    'div[role="dialog"] div[role="button"][aria-label*="Send"]',
    'span[data-testid="send"]',
    'div[role="button"][aria-label*="Enviar"]',
    'div[role="button"][aria-label*="Send"]',
]
SEL_ABRIR = [
    'a[href*="web.whatsapp.com"]',
    'div[role="button"]:has-text("Abrir chat")',
    'div[role="button"]:has-text("Open chat")',
    'button:has-text("Abrir chat")',
    'button:has-text("Open chat")',
    'a:has-text("Abrir chat")',
    'a:has-text("Open chat")',
]
SEL_NO_MIEMBRO = [
    r"Unirse al grupo",
    r"Join group",
    r"Solicitar unirme",
    r"Request to join",
]
PRE_RE = re.compile(
    r"^\[(\d{1,2}:\d{2}(?:\s*[ap]\.?\s*m\.?)?),\s*(\d{1,2}/\d{1,2}/\d{2,4})\]\s*(.+?):\s*$",
    re.I,
)
CODIGO_RE = re.compile(r"chat\.whatsapp\.com/(?:invite/)?([A-Za-z0-9]+)")


class ErrorWhatsApp(RuntimeError):
    """Fallo operativo hablando con WhatsApp Web."""


class SinSesion(ErrorWhatsApp):
    """No hay sesion vinculada en el perfil de WhatsApp Web."""


class NoEsMiembro(ErrorWhatsApp):
    """La cuenta no pertenece al grupo: hay que unirse a mano."""


@dataclass
class MensajeWA:
    texto: str
    autor: str = ""
    fecha: str = ""
    id: str = ""
    bruto: str = ""


@dataclass
class ResultadoWA:
    nombre: str
    ok: bool = False
    detalle: str = ""


def normalizar_codigo(codigo: str) -> str:
    """Limpia un codigo pegado. A veces el enlace viene pegado con la palabra 'Grupo'."""
    codigo = (codigo or "").strip()
    if codigo[-5:].lower() == "grupo" and len(codigo) > 22 and 18 <= len(codigo) - 5 <= 26:
        codigo = codigo[:-5]
    return codigo if 18 <= len(codigo) <= 26 else ""


def codigo_de(grupo: dict) -> str:
    codigo = normalizar_codigo(str(grupo.get("codigo") or ""))
    if codigo:
        return codigo
    m = CODIGO_RE.search(str(grupo.get("url") or ""))
    return normalizar_codigo(m.group(1)) if m else ""


def clave_de(grupo: dict) -> str:
    """Identificador estable: id, codigo del enlace o nombre exacto del grupo."""
    return (
        str(grupo.get("id") or "").strip()
        or codigo_de(grupo)
        or str(grupo.get("nombre") or "").strip()
    )


def _parse_pre(pre: str) -> tuple[str, str]:
    m = PRE_RE.match((pre or "").strip())
    if not m:
        return "", ""
    hora, fecha, autor = m.groups()
    hora_txt = re.sub(r"\s+", " ", hora.lower().replace(".", " ")).strip()
    hora_txt = re.sub(r"([ap])\s+m", r"\1m", hora_txt).upper()
    for formato in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            dia = datetime.strptime(fecha, formato).date()
        except ValueError:
            continue
        for formato_hora in ("%H:%M", "%I:%M %p"):
            try:
                h = datetime.strptime(hora_txt, formato_hora).time()
            except ValueError:
                continue
            return autor.strip(), datetime.combine(dia, h).isoformat(timespec="seconds")
    return autor.strip(), ""


def _normalizar_nombre(texto: str) -> str:
    limpio = unicodedata.normalize("NFKD", texto or "")
    limpio = "".join(c for c in limpio if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-z]+", " ", limpio.lower()).strip()


def _consultas_busqueda(nombre: str) -> list[str]:
    base = re.sub(r"\s+", " ", nombre or "").strip()
    candidatos = [
        base,
        base.replace(",", " "),
        re.sub(r"[^0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ ]+", " ", base),
        base.split(",")[0],
        " ".join(base.split()[:2]),
    ]
    salida: list[str] = []
    vistos: set[str] = set()
    for consulta in candidatos:
        consulta = re.sub(r"\s+", " ", consulta).strip()
        clave = _normalizar_nombre(consulta)
        if consulta and clave and clave not in vistos:
            vistos.add(clave)
            salida.append(consulta)
    return salida


# Estado de los mensajes PROPIOS que aparecieron después de `previa` (data-id del último mensaje antes de enviar).
# <svg><title>: ic-schedule = enviando, ic-error = falló, ...delivered / ...check / ...read = enviado.
JS_FILA_ID = """const idDe = m => (m.closest('[data-id]') || m.querySelector('[data-id]'))?.getAttribute('data-id') || '';
  const filas = [...document.querySelectorAll('#main [role="row"]')];"""
JS_ULTIMA_FILA = "() => {" + JS_FILA_ID + " return filas.length ? idDe(filas[filas.length - 1]) : ''; }"
JS_ESTADO_ENVIO = "previa => {" + JS_FILA_ID + """
  const corte = previa ? filas.map(idDe).lastIndexOf(previa) : -1;
  const marcas = m => [...m.querySelectorAll('svg title')].map(t => t.textContent || '')
    .concat([...m.querySelectorAll('[data-icon]')].map(e => e.getAttribute('data-icon') || ''));
  const propia = m => marcas(m).includes('tail-out') || !!m.querySelector('.message-out')
    || [...m.querySelectorAll('[aria-label]')].some(e => /^(Tú|You):?$/.test((e.getAttribute('aria-label') || '').trim()));
  const nuevas = (previa && corte < 0 ? filas.slice(-1) : filas.slice(corte + 1)).filter(propia).map(marcas);
  const hay = (m, re) => m.some(x => re.test(x));
  return { propios: nuevas.length, error: nuevas.some(m => hay(m, /(^|-)error$/)),
           enviados: nuevas.filter(m => !hay(m, /schedule|msg-time|clock/) && hay(m, /delivered|check|(^|-)read$/)).length };
}"""


@dataclass
class BotWhatsApp:
    headless: bool = False
    carpeta_perfil: Path = field(default_factory=lambda: PERFIL_WA)
    _pw: object = field(default=None, repr=False)
    _browser: object = field(default=None, repr=False)
    _ctx: object = field(default=None, repr=False)
    _propio: bool = field(default=False, repr=False)
    page: object = field(default=None, repr=False)

    # ---------------------------------------------------------------- ciclo de vida
    def __enter__(self) -> "BotWhatsApp":
        self.carpeta_perfil.mkdir(parents=True, exist_ok=True)
        try:
            self._pw = sync_playwright().start()
            # Si otro programa (cola, Telegram, monitor) ya tiene WhatsApp abierto con CDP,
            # se usa esa ventana en una pestana nueva en vez de abrir otra.
            if PERFIL_COMPARTIDO:
                try:
                    self._browser = self._pw.chromium.connect_over_cdp(CDP, timeout=4000)
                except PlaywrightError:
                    self._browser = None
            if self._browser is not None and self._browser.contexts:
                self._ctx = self._browser.contexts[0]
                self.page = self._ctx.new_page()
                self._propio = False
            else:
                self._browser = None
                preparar_perfil(self.carpeta_perfil)
                self._ctx = self._pw.chromium.launch_persistent_context(
                    user_data_dir=str(self.carpeta_perfil),
                    headless=self.headless,
                    viewport={"width": 1440, "height": 900},
                    locale="es-PE",
                    timezone_id="America/Lima",
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        f"--disk-cache-size={CACHE_MAX_BYTES}",
                        "--start-maximized",
                        # Minimizada o tapada, Chrome deja de actualizar la pagina y la lista de chats
                        # no cambia aunque lleguen mensajes: la escucha en vivo necesita que siga viva.
                        "--disable-background-timer-throttling",
                        "--disable-backgrounding-occluded-windows",
                        "--disable-renderer-backgrounding",
                    ] + ([f"--remote-debugging-port={PUERTO_CDP}"] if PERFIL_COMPARTIDO else []),
                )
                self._propio = True
                self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
                if self.headless:
                    self._ocultar_headless()
            self.page.set_default_timeout(25000)
        except PlaywrightError as exc:
            self._cerrar()
            raise ErrorWhatsApp(
                "no se pudo abrir el navegador de WhatsApp. Cierra otra ventana de WhatsApp Web "
                f"que use el mismo perfil y vuelve a intentar: {exc}"
            ) from exc
        return self

    def _ocultar_headless(self) -> None:
        """WhatsApp Web rechaza «HeadlessChrome» (pide «Chrome 100 o posterior»): mismo Chrome sin esa palabra.
        Igual que monitor-scraping/lector_whatsapp.py (21-12-2026)."""
        try:
            ua = self.page.evaluate("navigator.userAgent")
            if "HeadlessChrome" not in ua:
                return
            cdp = self._ctx.new_cdp_session(self.page)
            cdp.send("Network.setUserAgentOverride", {
                "userAgent": ua.replace("HeadlessChrome", "Chrome"),
                "acceptLanguage": "es-PE,es",
                "platform": "Win32",
            })
        except Exception:  # noqa: BLE001
            pass

    def __exit__(self, *_exc) -> None:
        self._cerrar()

    def _cerrar(self) -> None:
        if self.page is not None:
            try:
                if not self.page.is_closed():
                    self.page.close()
            except PlaywrightError:
                pass
            self.page = None
        if self._propio and self._ctx is not None:
            try:
                self._ctx.close()
            except PlaywrightError:
                pass
        self._ctx = None
        self._browser = None
        # Siempre se detiene Playwright, tambien si solo nos conectamos por CDP: detenerlo no cierra
        # la ventana ajena, y si queda vivo el siguiente sync_playwright() del mismo hilo falla con
        # "Sync API inside the asyncio loop" (15-11-2026, escucha con la ventana del login abierta).
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:  # noqa: BLE001
            pass
        self._pw = None
        if self._propio:
            liberado = limpiar_cache(self.carpeta_perfil)
            if liberado:
                print(f"  [cache] whatsapp: {liberado / 1024 / 1024:.0f} MB liberados")

    # ---------------------------------------------------------------- sesion
    def abrir(self, permitir_qr: bool = False, timeout: int = 45) -> None:
        try:
            self.page.goto(WA_URL, wait_until="domcontentloaded")
        except PlaywrightError as exc:
            raise ErrorWhatsApp(f"no se pudo cargar WhatsApp Web: {exc}") from exc
        self._pausa(2.5, 4.0)

        if self._esperar_lista(timeout=18):
            return
        if permitir_qr:
            # Login manual: el QR puede tardar en salir o en escanearse; se espera hasta 10 min
            # sin cerrar la ventana (15-11-2026: se cerraba antes de que dieran a escanear).
            print("  Escanea el código QR de WhatsApp Web desde el teléfono (tienes 10 minutos)...")
            if not self._esperar_lista(timeout=600):
                raise SinSesion("no se vinculó la sesión de WhatsApp Web")
            return
        if self._hay_qr():
            if not permitir_qr:
                raise SinSesion(
                    "WhatsApp Web no tiene sesión. Abre 'Entrar a WhatsApp' y escanea el QR "
                    "desde el teléfono del taller."
                )
            print("  Escanea el código QR de WhatsApp Web desde el teléfono...")
            if not self._esperar_lista(timeout=180):
                raise SinSesion("no se vinculó la sesión de WhatsApp Web")
            return
        if not self._esperar_lista(timeout=timeout):
            raise ErrorWhatsApp("WhatsApp Web no terminó de cargar la lista de chats")

    def _hay_qr(self) -> bool:
        try:
            if self.page.locator('canvas[aria-label*="Scan"], canvas[aria-label*="QR"], div[data-ref] canvas').count() > 0:
                return True
            return self.page.get_by_text(
                re.compile(
                    r"Escanea el c[oó]digo QR|Scan the QR code|WhatsApp on your computer|"
                    r"WhatsApp en tu computadora|Vincula con tu tel[eé]fono",
                    re.I,
                )
            ).count() > 0
        except PlaywrightError:
            return False

    def _esperar_lista(self, timeout: int = 30) -> bool:
        inicio = time.time()
        while time.time() - inicio < timeout:
            for sel in SEL_LISTA:
                try:
                    loc = self.page.locator(sel).first
                    if loc.count() > 0 and loc.is_visible(timeout=800):
                        return True
                except PlaywrightError:
                    continue
            time.sleep(0.8)
        return False

    # ---------------------------------------------------------------- chat
    def abrir_grupo(self, grupo: dict) -> str:
        """Abre el chat del grupo. No se une: si no eres miembro, lanza NoEsMiembro."""
        nombre = str(grupo.get("nombre") or "").strip()
        codigo = codigo_de(grupo)
        url = str(grupo.get("url") or "").strip()
        if not url and codigo:
            url = f"https://chat.whatsapp.com/{codigo}"

        if url:
            try:
                self.page.goto(url, wait_until="domcontentloaded")
            except PlaywrightError as exc:
                raise ErrorWhatsApp(f"no se pudo abrir el enlace del grupo: {exc}") from exc
            self._pausa(2.5, 4.0)
            if self._no_miembro():
                raise NoEsMiembro("la cuenta no es miembro del grupo; únete a mano primero")
            self._click_abrir_chat()
            if not self._esperar_chat(timeout=12) and nombre:
                self._buscar_chat(nombre)
                self._esperar_chat(timeout=15)

        if not url:
            if not nombre:
                raise ErrorWhatsApp("el grupo no tiene enlace ni nombre para buscarlo")
            # Primero clic en su fila de la lista de chats: el buscador de WhatsApp falla con
            # nombres con espacios raros ("GAMARRA , L-V", "COSTUREROS␣␣SJL").
            if self._abrir_desde_lista(nombre) and self._esperar_chat(timeout=15):
                # nunca publicar sin confirmar que el chat abierto ES el grupo (antes no se verificaba)
                if not self._nombre_coincide(nombre):
                    raise ErrorWhatsApp(
                        f"el chat abierto no coincide con '{nombre}'; no se publicó nada"
                    )
                return self._nombre_chat() or nombre
            if not self._buscar_chat(nombre):
                # WhatsApp recién abierto a veces aún no indexa la búsqueda: un segundo intento
                self._pausa(4.0, 6.0)
                if not self._buscar_chat(nombre):
                    raise ErrorWhatsApp("no se encontró el grupo en la lista de chats (ni en archivados)")
            if not self._esperar_chat(timeout=20):
                raise ErrorWhatsApp("el chat del grupo no cargó")
            if not self._nombre_coincide(nombre):
                raise ErrorWhatsApp(
                    f"el chat abierto no coincide con '{nombre}'; revisa el nombre exacto del grupo"
                )
        elif not self._chat_abierto():
            if not nombre:
                raise ErrorWhatsApp(
                    "el enlace no abrió el chat y el grupo no tiene nombre para buscarlo"
                )
            if not self._buscar_chat(nombre):
                raise ErrorWhatsApp("no se encontró el grupo en la lista de chats")
            if not self._esperar_chat(timeout=20):
                raise ErrorWhatsApp("el chat del grupo no cargó")
        return self._nombre_chat() or nombre

    def _abrir_desde_lista(self, nombre: str) -> bool:
        objetivo = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"[\u00a0\u202a\u202c\s]+", " ", nombre or "").strip().lower())
        try:  # el aviso "notificaciones desactivadas" tapa las primeras filas
            aviso = self.page.locator('#side button[aria-label*="errar"], #side span[data-icon="x"]').first
            if aviso.count() and aviso.is_visible():
                aviso.click(timeout=2000)
        except PlaywrightError:
            pass
        panel = self.page.locator("#pane-side")
        try:
            panel.evaluate("el => el.scrollTo(0, 0)")
            for _ in range(15):
                hallado = self.page.evaluate(r"""(objetivo) => {
                  const norma = t => (t || '').replace(/[\u00a0\u202a\u202c\s]+/g, ' ').trim().toLowerCase().replace(/\s+([,.;:!?])/g, '$1');
                  // solo el NOMBRE de cada chat (primer span[title] de la fila): la vista previa del último
                  // mensaje también trae title y abría el chat equivocado (bug 04-11-2026)
                  let els = [...document.querySelectorAll('#pane-side [role="listitem"], #pane-side [role="row"]')]
                    .map(f => f.querySelector('span[title]')).filter(Boolean);
                  if (!els.length) els = [...document.querySelectorAll('#pane-side span[title]')];
                  const i = els.findIndex(e => norma(e.getAttribute('title')) === objetivo);
                  if (i < 0) return false;
                  const fila = els[i].closest('[role="listitem"], [role="row"], div[tabindex="-1"]') || els[i];
                  fila.setAttribute('data-hx-chat', '1');
                  fila.scrollIntoView({ block: 'center' });
                  return true;
                }""", objetivo)
                if hallado:
                    self.page.wait_for_timeout(500)
                    fila = self.page.locator('#pane-side [data-hx-chat="1"]').first
                    try:
                        fila.click(timeout=5000)
                    except PlaywrightError:
                        fila.click(timeout=5000, force=True)
                    self.page.wait_for_timeout(2000)
                    self.page.evaluate("() => document.querySelectorAll('[data-hx-chat]').forEach(e => e.removeAttribute('data-hx-chat'))")
                    return True
                panel.evaluate("el => el.scrollBy(0, el.clientHeight)")
                self.page.wait_for_timeout(600)
        except PlaywrightError:
            return False
        return False

    def _no_miembro(self) -> bool:
        for patron in SEL_NO_MIEMBRO:
            try:
                if self.page.get_by_text(re.compile(patron, re.I)).count() > 0:
                    return True
            except PlaywrightError:
                continue
        return False

    def _click_abrir_chat(self) -> bool:
        antes = len(self._ctx.pages)
        for sel in SEL_ABRIR:
            try:
                loc = self.page.locator(sel).first
                if loc.count() == 0 or not loc.is_visible(timeout=1200):
                    continue
                loc.click(timeout=5000)
                time.sleep(2.0)
                if len(self._ctx.pages) > antes:
                    self.page = self._ctx.pages[-1]
                    self.page.set_default_timeout(25000)
                return True
            except PlaywrightError:
                continue
        return False

    def _buscar_chat(self, nombre: str) -> bool:
        caja = None
        for sel in SEL_BUSCAR:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0 and loc.is_visible(timeout=1000):
                    caja = loc
                    break
            except PlaywrightError:
                continue
        if caja is None:
            return False
        if self._chat_abierto() and self._nombre_coincide(nombre):
            return True
        for consulta in _consultas_busqueda(nombre):
            try:
                caja.click(timeout=4000)
                caja.fill(consulta)
                time.sleep(1.8)
                # Los grupos ARCHIVADOS no están en la lista principal, pero sí en los resultados del
                # buscador (bug 04-11-2026: 4 grupos archivados fallaban con "no se encontró el grupo").
                # Se abre la fila cuyo NOMBRE coincide exacto y se confirma antes de publicar.
                if self._abrir_desde_lista(nombre) and self._esperar_chat(timeout=10) and self._nombre_coincide(nombre):
                    return True
                self.page.keyboard.press("Enter")
                time.sleep(2.0)
                if self._chat_abierto() and self._nombre_coincide(nombre):
                    return True
                if self._click_resultado(nombre):
                    if self._esperar_chat(timeout=8) and self._nombre_coincide(nombre):
                        return True
            except PlaywrightError:
                continue
        return False

    def _click_resultado(self, nombre: str) -> bool:
        esperado = _normalizar_nombre(nombre)
        for sel in SEL_RESULTADO:
            try:
                filas = self.page.locator(sel)
                total = min(filas.count(), 30)
                for i in range(total):
                    fila = filas.nth(i)
                    if not fila.is_visible():
                        continue
                    span = fila.locator("span[title]").first
                    titulo = span.get_attribute("title") if span.count() > 0 else ""
                    if titulo and _normalizar_nombre(titulo) == esperado:
                        fila.click(timeout=4000)
                        time.sleep(2.0)
                        return True
            except PlaywrightError:
                continue
        return False

    def _chat_abierto(self) -> bool:
        try:
            if self.page.locator("#main").count() == 0:
                return False
            return self._caja_texto() is not None
        except PlaywrightError:
            return False

    def _esperar_chat(self, timeout: int = 20) -> bool:
        inicio = time.time()
        while time.time() - inicio < timeout:
            if self._chat_abierto():
                return True
            time.sleep(0.6)
        return False

    def _nombre_chat(self) -> str:
        for sel in (
            '#main header [data-testid="conversation-info-header-chat-title"]',
            '#main header span[title]',
            '#main header span',
        ):
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0:
                    texto = (loc.get_attribute("title") or loc.inner_text() or "").strip()
                    if texto:
                        return texto
            except PlaywrightError:
                continue
        return ""

    def _nombre_coincide(self, esperado: str) -> bool:
        actual = self._nombre_chat()
        if not actual:
            return False
        return _normalizar_nombre(actual) == _normalizar_nombre(esperado)

    # ---------------------------------------------------------------- lectura
    def leer_mensajes(self, limite: int = 80, scrolls: int = 8) -> list[MensajeWA]:
        self._scroll_arriba(scrolls)
        try:
            crudos = self.page.evaluate(
                """() => {
                    const modernos = [...document.querySelectorAll('[data-testid="msg-container"]')];
                    const nodos = modernos.length
                        ? modernos
                        : [...document.querySelectorAll('div.message-in, div[data-id^="false_"]')];
                    let direccion = '';
                    return nodos.map((n) => {
                        const tail = n.querySelector(
                            '[data-testid="tail-in"], [data-testid="tail-out"], '
                            + '[data-icon="tail-in"], [data-icon="tail-out"]'
                        );
                        if (tail) {
                            direccion = tail.getAttribute('data-testid')
                                || tail.getAttribute('data-icon') || direccion;
                        }
                        const pre = n.querySelector('[data-pre-plain-text]')
                            || n.closest('[data-pre-plain-text]');
                        const textos = [...n.querySelectorAll('span.selectable-text')]
                            .filter((e) => !e.classList.contains('quoted-mention'))
                            .filter((e) => !e.closest('[data-testid="quoted-message"]'))
                            .map((e) => (e.innerText || '').trim()).filter(Boolean);
                        const contenedor = n.closest('[data-id]');
                        return {
                            pre: pre ? (pre.getAttribute('data-pre-plain-text') || '') : '',
                            texto: textos.join('\\n').trim() || (n.innerText || '').trim(),
                            id: n.getAttribute('data-id')
                                || (contenedor ? contenedor.getAttribute('data-id') : '') || '',
                            clase: n.className || '',
                            direccion,
                            moderno: modernos.length > 0,
                        };
                    });
                }"""
            )
        except PlaywrightError as exc:
            raise ErrorWhatsApp(f"no se pudieron leer los mensajes: {exc}") from exc

        vistos: set[str] = set()
        salida: list[MensajeWA] = []
        for crudo in crudos or []:
            if crudo.get("moderno"):
                if not (crudo.get("pre") or "").strip():
                    continue
                if crudo.get("direccion") != "tail-in":
                    continue
            clave = crudo.get("id") or f"{crudo.get('pre')}|{crudo.get('texto')}"
            if clave in vistos:
                continue
            vistos.add(clave)
            texto = (crudo.get("texto") or "").strip()
            if len(texto) < 4 or texto in ("...", "Esperando este mensaje", "Waiting for this message"):
                continue
            autor, fecha = _parse_pre(crudo.get("pre") or "")
            salida.append(
                MensajeWA(
                    texto=texto,
                    autor=autor,
                    fecha=fecha,
                    id=crudo.get("id") or "",
                    bruto=crudo.get("pre") or "",
                )
            )
        return salida[-max(1, limite):]

    def _scroll_arriba(self, veces: int = 8) -> None:
        if veces <= 0:
            return
        try:
            self.page.locator("#main").hover()
        except PlaywrightError:
            return
        for _ in range(veces):
            try:
                self.page.mouse.wheel(0, -1400)
            except PlaywrightError:
                break
            time.sleep(random.uniform(0.7, 1.2))
        time.sleep(0.8)

    # ---------------------------------------------------------------- envio
    def publicar_en_grupo(self, grupo: dict, texto: str, imagen: str | Path | list[str] = "") -> ResultadoWA:
        nombre = str(grupo.get("nombre") or codigo_de(grupo) or "grupo")
        try:
            self.abrir_grupo(grupo)
        except NoEsMiembro as exc:
            return ResultadoWA(nombre, False, str(exc))
        except ErrorWhatsApp as exc:
            return ResultadoWA(nombre, False, str(exc))
        if not self.enviar(texto, imagen):
            self.diagnostico("enviar")
            return ResultadoWA(nombre, False, "no se pudo enviar el mensaje")
        # Bug 04-11-2026: se cerraba el navegador con el mensaje aún subiendo (reloj / "!" rojo).
        # Solo cuenta como publicado cuando WhatsApp ya no tiene nada pendiente en el chat.
        pendiente = self._esperar_envio_completo()
        if pendiente:
            self.diagnostico("enviar_pendiente")
            return ResultadoWA(nombre, False, pendiente)
        return ResultadoWA(nombre, True, "publicado")

    def _ultima_fila(self) -> str:
        """data-id del último mensaje del chat: lo que aparezca después es lo que acabamos de enviar."""
        try:
            return str(self.page.evaluate(JS_ULTIMA_FILA) or "")
        except PlaywrightError:
            return ""

    def _esperar_envio_completo(self, timeout: int = 300) -> str:
        """Espera el check de WhatsApp en lo recién enviado. Devuelve "" solo si TODO salió.

        Bug 22-12-2026: se daba por enviado al no ver el reloj, pero el mensaje aún no estaba en el chat;
        se cerraba el navegador y el video quedaba con «!» rojo. Ahora hace falta ver el check.
        """
        estado = {}
        fin = time.time() + timeout
        while time.time() < fin:
            try:
                estado = self.page.evaluate(JS_ESTADO_ENVIO, getattr(self, "_fila_previa", ""))
            except PlaywrightError:
                return "no se pudo confirmar el envío"
            if estado.get("error"):
                return "WhatsApp marcó el mensaje con error (no se envió)"
            if estado.get("propios") and estado.get("enviados") == estado.get("propios"):
                return ""
            time.sleep(2)
        if not estado.get("propios"):
            return "el mensaje no apareció en el chat"
        return f"el mensaje se quedó 'enviando' más de {timeout // 60} minutos"

    def enviar(self, texto: str, imagen: str | Path | list[str] = "") -> bool:
        texto = (texto or "").strip()
        imagenes = [imagen] if isinstance(imagen, (str, Path)) else list(imagen or [])
        imagenes = [x for x in imagenes if str(x).strip()]
        if not texto and not imagenes:
            return False
        self._fila_previa = self._ultima_fila()
        if imagenes:
            estado = self._adjuntar_imagen(imagenes, texto)
            if estado == "con_texto":
                return True
            if estado == "sin_texto":
                return self._enviar_texto(texto) if texto else True
            return False
        return self._enviar_texto(texto)

    def _caja_texto(self):
        for sel in SEL_CAJA:
            try:
                loc = self.page.locator(sel).last
                if loc.count() > 0 and loc.is_visible(timeout=800):
                    return loc
            except PlaywrightError:
                continue
        return None

    def _enviar_texto(self, texto: str) -> bool:
        caja = self._caja_texto()
        if caja is None:
            return False
        try:
            caja.click(timeout=5000)
            time.sleep(0.4)
            self.page.keyboard.press("Control+A")
            self.page.keyboard.press("Delete")
            self.page.keyboard.insert_text(texto)
            time.sleep(0.6)
            self.page.keyboard.press("Enter")
        except PlaywrightError:
            return False
        # WhatsApp muestra los emojis como imagenes y antepone la vista previa del enlace:
        # se comparan solo letras y numeros.
        def letras(t: str) -> str:
            return re.sub(r"[^0-9a-záéíóúñü]+", "", (t or "").lower())

        inicio = letras(texto)[:30]
        for _ in range(16):
            time.sleep(0.6)
            if inicio and inicio in letras(self._ultimo_saliente()):
                return True
        return False

    def _ultimo_saliente(self) -> str:
        """Texto de los ultimos mensajes del chat (WhatsApp Web ya no marca los enviados con
        'message-out'; el texto exacto del anuncio solo puede ser nuestro)."""
        try:
            return self.page.evaluate(
                "() => [...document.querySelectorAll('[data-id]')].slice(-4).map(e => e.innerText || '').join(' ')"
            ).strip()
        except PlaywrightError:
            return ""

    def _adjuntar_imagen(self, imagen: str | Path | list[str], texto: str) -> str:
        valores = [imagen] if isinstance(imagen, (str, Path)) else list(imagen)
        rutas = []
        for valor in valores:
            ruta = Path(valor)
            if not ruta.is_absolute():
                ruta = RAIZ / ruta
            if not ruta.exists():
                return "falla"
            try:
                rutas.append(str(limpiar(ruta)))
            except (OSError, RuntimeError) as exc:
                print(f"     [aviso] no se pudo limpiar la metadata de la imagen: {exc}")
                return "falla"
        if not rutas:
            return "falla"

        adjunto = None
        for sel in SEL_ADJUNTAR:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0 and loc.is_visible(timeout=1500):
                    adjunto = loc
                    break
            except PlaywrightError:
                continue
        if adjunto is None:
            return "falla"
        try:
            adjunto.click(timeout=5000)
            time.sleep(random.uniform(0.6, 1.0))
            # Bug 04-11-2026: WhatsApp Web ya no tiene el campo de "Fotos y videos" hasta que se pulsa esa
            # opción; el único input[type=file] a la vista era el de stickers y el cartel llegaba como
            # STICKER, sin texto. Ahora se pulsa "Fotos y videos" y se entrega el archivo a ese selector.
            opcion = None
            for etiqueta in ("Fotos y videos", "Fotos y vídeos", "Photos & videos", "Photos & Videos"):
                loc = self.page.get_by_text(etiqueta, exact=True).last
                if loc.count() > 0 and loc.is_visible(timeout=800):
                    opcion = loc
                    break
            if opcion is not None:
                with self.page.expect_file_chooser(timeout=8000) as selector:
                    opcion.click(timeout=4000)
                selector.value.set_files(rutas)
            else:
                # versión vieja de WhatsApp Web: el campo ya existe y acepta video (el de stickers no)
                entrada = self.page.locator('input[type="file"][accept*="video"]').first
                if entrada.count() == 0:
                    print("     [aviso] no encontré 'Fotos y videos' en el menú de adjuntar: no se envía (evita stickers)")
                    self.page.keyboard.press("Escape")
                    return "falla"
                entrada.set_input_files(rutas)
        except PlaywrightError:
            return "falla"

        caption = None
        for _ in range(24):
            time.sleep(0.5)
            for sel in SEL_CAPTION:
                try:
                    loc = self.page.locator(sel).last
                    if loc.count() > 0 and loc.is_visible(timeout=600):
                        caption = loc
                        break
                except PlaywrightError:
                    continue
            if caption is not None:
                break

        if caption is not None and texto:
            try:
                caption.click(timeout=4000)
                self.page.keyboard.insert_text(texto)
                time.sleep(0.6)
                if self._click_enviar():
                    time.sleep(1.5)
                    return "con_texto"
                self.page.keyboard.press("Enter")
                time.sleep(1.5)
                return "con_texto"
            except PlaywrightError:
                return "falla"

        if self._click_enviar():
            time.sleep(1.5)
            return "sin_texto" if texto else "con_texto"
        try:
            self.page.keyboard.press("Enter")
            time.sleep(1.5)
            return "sin_texto" if texto else "con_texto"
        except PlaywrightError:
            return "falla"

    def _click_enviar(self) -> bool:
        for sel in SEL_ENVIAR:
            try:
                loc = self.page.locator(sel).last
                if loc.count() > 0 and loc.is_visible(timeout=800):
                    loc.click(timeout=5000)
                    return True
            except PlaywrightError:
                continue
        return False

    # ---------------------------------------------------------------- diagnostico
    def diagnostico(self, nombre: str) -> None:
        try:
            LOGS.mkdir(parents=True, exist_ok=True)
            ruta = LOGS / f"wa_{nombre}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            self.page.screenshot(path=str(ruta), full_page=False)
            print(f"     [diagnostico] captura: {ruta}")
        except (OSError, PlaywrightError):
            pass

    @staticmethod
    def _pausa(minimo: float, maximo: float) -> None:
        time.sleep(random.uniform(minimo, maximo))


def iniciar_sesion_whatsapp(headless: bool = False) -> int:
    """Abre WhatsApp Web y espera el QR. Deja la sesion guardada en perfiles/whatsapp."""
    try:
        with BotWhatsApp(headless=headless) as bot:
            bot.abrir(permitir_qr=True)
            print("\n  Sesión de WhatsApp Web lista. Puedes cerrar la ventana o pulsar Enter.")
            try:
                input()
            except EOFError:
                pass
    except ErrorWhatsApp as exc:
        print(f"\n  [error] {exc}\n  Pulsa Enter para cerrar.")
        try:
            input()
        except EOFError:
            pass
        return 1
    return 0
