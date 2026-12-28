"""Capa de automatizacion de Facebook (grupos) con Playwright.

Responsabilidades:
  - abrir el navegador con un perfil persistente e iniciar sesion (a mano, con 2FA si hace falta)
  - resolver nombres de grupo a su URL /groups/<id>
  - publicar texto + imagen (cartel) en el grupo
  - si la automatizacion falla, dejar el grupo abierto para publicarlo a mano

Facebook cambia su DOM seguido, asi que cada elemento se busca por una lista de
candidatos y se usa el primero que exista y sea visible.
"""

from __future__ import annotations

import os
import re
from datetime import datetime
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from limpiar_metadata import limpiar

RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from chrome_perfil import CACHE_MAX_BYTES, limpiar_cache, preparar_perfil

import hashlib
import urllib.request
import json

FB_URL = "https://www.facebook.com/"
FB_BUSCAR_GRUPOS = "https://www.facebook.com/search/groups/?q={}"

# Monitor SC usa CDP_BASE = 9222 y calcula el puerto con hash del ID de cuenta
CDP_BASE = 9222

def puerto_cdp(cuenta_id: str) -> int:
    """Calcula el puerto CDP usando la misma fórmula que el monitor SC."""
    numero = int(hashlib.sha256(str(cuenta_id).encode()).hexdigest()[:6], 16)
    return CDP_BASE + numero % 500

def obtener_puerto_cdp_de_monitor(cuenta_id: str, monitor_url: str = "http://127.0.0.1:8095") -> int | None:
    """Consulta al monitor SC por el puerto CDP de una cuenta.
    Si el monitor no responde, usa el cálculo local (mismo resultado que el monitor).
    """
    try:
        with urllib.request.urlopen(f"{monitor_url}/api/reparto?cuenta={cuenta_id}", timeout=5) as r:
            d = json.load(r)
            # El monitor puede devolver el puerto en 'puerto_cdp' o 'estado_sesion' puede indicar actividad
            if 'puerto_cdp' in d:
                return d['puerto_cdp']
            if d.get('publica') and d.get('estado_sesion') == 'activa':
                # Calcular localmente si está activo
                return puerto_cdp(cuenta_id)
    except Exception:
        pass
    return puerto_cdp(cuenta_id)

# Determinar el puerto CDP: prioridad a CHAMBATEX_FB_CDP, sino consultar monitor, sino calcular localmente
_FB_Cuenta_ID = os.environ.get("CHAMBATEX_FB_Cuenta", "fb-001")  # ID de cuenta para cálculo
FB_PORT = int(os.environ.get("CHAMBATEX_FB_CDP", str(obtener_puerto_cdp_de_monitor(_FB_Cuenta_ID, "http://127.0.0.1:8095"))))
FB_CDP = f"http://127.0.0.1:{FB_PORT}"

# Selectores: se prueban en orden hasta encontrar uno visible.
SEL_BUSCADOR = [
    'div[role="search"] input[type="search"]',
    'input[aria-label="Buscar en Facebook"]',
    'input[aria-label="Search Facebook"]',
    'input[role="combobox"]',
    'input[type="text"][name="q"]',
]

# Selectores del compositor de un grupo (se proban en orden).
SEL_DISPARADOR = [
    'div[role="button"]:has-text("Escribe algo")',
    'div[role="button"]:has-text("Write something")',
    'div[role="button"]:has-text("Crear una publicación")',
    'div[role="button"]:has-text("Create a post")',
    'div[aria-label="Crear una publicación"]',
]

SEL_CAJA = [
    'div[role="dialog"] div[role="textbox"][aria-label^="Crea una publicación"]',
    'div[role="dialog"] div[role="textbox"][aria-label^="Create a post"]',
    'div[role="dialog"] div[role="textbox"][contenteditable="true"]',
    'div[role="dialog"] div[contenteditable="true"][role="textbox"]',
]

SEL_PUBLICAR = [
    'div[role="dialog"] div[role="button"][aria-label="Publicar"]',
    'div[role="dialog"] div[aria-label="Publicar"]',
    'div[role="dialog"] div[role="button"][aria-label="Post"]',
]

SEL_FOTO = [
    'div[role="dialog"] div[aria-label="Foto/vídeo"]',
    'div[role="dialog"] div[aria-label="Photo/video"]',
    'div[role="dialog"] div[aria-label="Foto/video"]',
    'div[role="dialog"] div[aria-label="Fotografía/video"]',
]


class ErrorFacebook(RuntimeError):
    """Fallo operativo hablando con Facebook."""


class ErrorSesionFacebook(ErrorFacebook):
    """Facebook pide verificación (checkpoint) o cerró la sesión: hace falta Percy."""


@dataclass
class GrupoFacebook:
    nombre: str
    url: str = ""
    miembros: str = ""
    es_grupo: bool = True


FUERA_DE_LIMA = "grupo de fuera de Lima: "


@dataclass
class ResultadoFacebook:
    nombre: str
    ok: bool = False
    detalle: str = ""


SIN_CONFIRMAR = "enviado, sin confirmar: no encontré la publicación en el grupo"
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def es_la_enviada(tarjeta: str, texto: str, minutos: int = 20) -> bool:
    """True si la tarjeta tiene el inicio del texto y su fecha es de hace pocos minutos.

    La fecha importa: el mismo mensaje pudo salir en ese grupo días antes.
    """
    def plano(t: str) -> str:
        return " ".join(re.findall(r"\w+", t.lower()))

    inicio = plano(texto)[:40]
    fecha = re.search(r"(\d{1,2}) de (\w+) de (\d{4}) a las (\d{1,2}):(\d{2})\s*([ap])", tarjeta, re.I)
    if not inicio or inicio not in plano(tarjeta) or not fecha:
        return False
    dia, mes, anio, hora, minuto, ap = fecha.groups()
    if mes.lower() not in MESES:
        return False
    salio = datetime(int(anio), MESES.index(mes.lower()) + 1, int(dia),
                     int(hora) % 12 + (12 if ap.lower() == "p" else 0), int(minuto))
    return abs((datetime.now() - salio).total_seconds()) <= minutos * 60


def perfil_externo() -> bool:
    return bool(os.environ.get("CHAMBATEX_FB_PROFILE"))


def _actor_esperado() -> str:
    return os.environ.get("CHAMBATEX_FB_ACTOR_ID", "").strip()


def _nombre_actor() -> str:
    return os.environ.get("CHAMBATEX_FB_ACTOR_NOMBRE", "").strip()


@dataclass
class BotFacebook:
    headless: bool = False
    carpeta_perfil: Path = field(
        default_factory=lambda: Path(os.environ.get("CHAMBATEX_FB_PROFILE") or RAIZ / "perfiles" / "facebook")
    )
    _pw: object = field(default=None, repr=False)
    _browser: object = field(default=None, repr=False)
    _ctx: object = field(default=None, repr=False)
    _propio: bool = field(default=False, repr=False)
    page: object = field(default=None, repr=False)

    # ---------------------------------------------------------------- ciclo de vida
    def __enter__(self) -> "BotFacebook":
        # El directorio del monitor puede ser el User Data real de Chrome.
        # preparar_perfil cierra procesos y puede borrar bloqueos y caché.
        if not perfil_externo():
            preparar_perfil(self.carpeta_perfil)
        self._pw = sync_playwright().start()
        # Prioridad 1: perfil persistente (reutiliza la sesion guardada en disco).
        # perfil_facebook ya lleva iniciada la sesion de Hiper Tex, asi que este
        # camino no vuelve a pedir login ni captcha.
        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--disk-cache-size={CACHE_MAX_BYTES}",
            "--start-maximized",
            f"--remote-debugging-port={FB_PORT}",
        ]
        if directorio := os.environ.get("CHAMBATEX_FB_PROFILE_DIR"):
            args.append(f"--profile-directory={directorio}")
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(
                user_data_dir=str(self.carpeta_perfil),
                headless=self.headless,
                locale="es-PE",
                args=args,
            )
            self._propio = True
            self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
            self.page.set_default_timeout(20000)
            return self
        except PlaywrightError:
            pass
        # Prioridad 2: buscar un Chrome abierto con la misma sesion via CDP.
        try:
            self._browser = self._pw.chromium.connect_over_cdp(FB_CDP, timeout=4000)
        except PlaywrightError:
            self._browser = None
        if self._browser is not None and self._browser.contexts:
            self._ctx = self._browser.contexts[0]
            # Usar la pagina existente de Facebook, no crear una nueva (la sesion esta en la pestaña actual)
            fb_page = None
            for pg in self._ctx.pages:
                if 'facebook' in pg.url.lower():
                    fb_page = pg
                    break
            if fb_page is None and self._ctx.pages:
                fb_page = self._ctx.pages[0]
            if fb_page is not None:
                self.page = fb_page
                self.page.set_default_timeout(20000)
                self._propio = False
                return self
            self.page = self._ctx.new_page()
            self.page.set_default_timeout(20000)
            self._propio = False
            return self
        raise ErrorFacebook("no se pudo conectar a ningun navegador con la sesion de Facebook")

    def __exit__(self, *exc):
        try:
            if getattr(self, "_propio", False) and self._ctx is not None:
                self._ctx.close()
        finally:
            if getattr(self, "_propio", False) and self._pw is not None:
                try:
                    self._pw.stop()
                except PlaywrightError:
                    pass
            # limpiar_cache borra directorios del perfil al superar el umbral.
            if not perfil_externo():
                liberado = limpiar_cache(self.carpeta_perfil)
                if liberado:
                    print(f"  [cache] facebook: {liberado / 1024 / 1024:.0f} MB liberados")

    # ---------------------------------------------------------------- utilidades
    def _visible(self, selector: str, timeout: int = 600) -> bool:
        try:
            return self.page.locator(selector).first.is_visible(timeout=timeout)
        except PlaywrightError:
            return False

    def _primero(self, selectores: list[str], timeout_ms: int = 15000):
        limite = time.time() + timeout_ms / 1000
        while time.time() < limite:
            for sel in selectores:
                try:
                    loc = self.page.locator(sel).first
                    if loc.is_visible(timeout=400):
                        return loc
                except PlaywrightError:
                    continue
            time.sleep(0.4)
        raise ErrorFacebook(f"no se encontro ningun elemento de: {selectores[0]}")

    # ---------------------------------------------------------------- sesion
    def abrir(self, espera_login: int = 600, avisar: bool = True) -> None:
        """Abre Facebook. Si no hay sesion, espera a que inicies tu sesion a mano.

        Con avisar=True (tandas automáticas), si Facebook pide verificación o login se manda
        captura a Telegram para que Percy lo resuelva, y otro aviso cuando vuelve (10-11-2026)."""
        import fb_verificacion
        if not self.page.url.startswith("http"):
            self.page.goto(FB_URL, wait_until="domcontentloaded")
        else:
            self.page.reload(wait_until="domcontentloaded")

        # Facebook tarda en pintar la sesión: antes de darla por cerrada se espera hasta 20 s
        # (sin esto, cada apertura daba un falso "sesión cerrada" y una alerta a Telegram).
        hasta = time.time() + 20
        while True:
            if self.sesion_activa():
                print(" Facebook: sesion iniciada.\n")
                if avisar:
                    fb_verificacion.resuelta()
                return
            if time.time() >= hasta or fb_verificacion.tipo_bloqueo(self.page.url) == "verificacion":
                break
            time.sleep(2)

        print("")
        print("=" * 70)
        print("  INICIA SESION EN FACEBOOK")
        print("  Se abrio el navegador. Escribe tu usuario y clave, y pasa el 2FA.")
        print("  La sesion queda guardada en este PC, no se vuelve a pedir.")
        print("=" * 70)
        print("")

        motivo = "login"
        if avisar:
            time.sleep(3)  # a veces Facebook redirige a /checkpoint recién después de cargar
            motivo = fb_verificacion.tipo_bloqueo(self.page.url) or "login"
            print(f"  Facebook: {'pide VERIFICACION' if motivo == 'verificacion' else 'sesion cerrada'} -> aviso a Telegram")
            fb_verificacion.avisar(self.page, motivo, f"Espero {espera_login // 60} min a que lo resuelvas.")
        limite = time.time() + espera_login
        siguiente_aviso = time.time() + 15
        while time.time() < limite:
            time.sleep(3)
            if self.sesion_activa():
                print(" Facebook: sesion iniciada.\n")
                if avisar:
                    fb_verificacion.resuelta()
                return
            if time.time() >= siguiente_aviso:
                restante = max(0, int(limite - time.time()))
                print(f"  esperando login... (quedan {restante // 60} min)  url: {self.page.url[:70]}")
                siguiente_aviso = time.time() + 15
        self.diagnostico("login")
        motivo = fb_verificacion.tipo_bloqueo(self.page.url) or motivo
        raise ErrorSesionFacebook(
            "Facebook pide verificar la cuenta y no se resolvio a tiempo."
            if motivo == "verificacion" else
            "no se pudo iniciar sesion en Facebook (se acabo el tiempo de espera)."
        )

    def bloqueo_actual(self) -> str:
        """'verificacion' / 'login' si Facebook nos sacó en medio de la tanda; si no, ''."""
        import fb_verificacion
        try:
            return fb_verificacion.tipo_bloqueo(self.page.url)
        except PlaywrightError:
            return ""

    def sesion_activa(self) -> bool:
        """True si la pagina es la de Facebook con la cuenta adentro.

        No existe un selector unico y estable, asi que se busca cualquiera de las
        senales de sesion iniciada que Facebook muestra (menu izquierdo con Grupos,
        avatar del perfil, etc.).
        """
        url = self.page.url.lower()
        if "login" in url or "checkpoint" in url:
            return False
        # Verificar si hay indicadores de sesion activa en el DOM
        for sel in (
            'div[role="navigation"] a[href*="/groups/"]',
            'div[role="navigation"] a[href*="/friends/"]',
            '[aria-label="Tu perfil"]',
            'div[role="feed"]',
            'div[role="navigation"]',
        ):
            try:
                if self.page.locator(sel).count() > 0:
                    return True
            except Exception:
                continue
        if self._visible("#login_form", timeout=300):
            return False
        if self._visible('input[name="pass"]', timeout=300):
            return False
        # Si no hay login form y la pagina cargo, asumir sesion activa
        try:
            if "facebook.com" in url and "login" not in url:
                return True
        except Exception:
            pass
        return False

    def diagnostico(self, nombre: str) -> None:
        """Guarda una captura y el texto visible para depurar a mano."""
        carpeta = RAIZ / "log_debug"
        carpeta.mkdir(exist_ok=True)
        marca = time.strftime("%H%M%S")
        try:
            self.page.screenshot(path=str(carpeta / f"{marca}_{nombre}.png"), full_page=False)
        except PlaywrightError:
            pass
        try:
            texto = self.page.inner_text("body")[:3000]
        except PlaywrightError:
            texto = ""
        with (carpeta / f"{marca}_{nombre}.txt").open("w", encoding="utf-8") as f:
            f.write(f"URL: {self.page.url}\n\n")
            f.write(texto)
        print(f"  [diagnostico] captura y texto en log_debug/{marca}_{nombre}.*")
        print(f"  [diagnostico] URL actual: {self.page.url}")

    # ---------------------------------------------------------------- busqueda
    def buscar_grupos(self, consulta: str, limite: int = 15) -> list[GrupoFacebook]:
        """Busca grupos por palabra clave y devuelve nombre + url."""
        url = FB_BUSCAR_GRUPOS.format(consulta.replace(" ", "%20"))
        self.page.goto(url, wait_until="domcontentloaded")
        time.sleep(2.5)
        self._scroll_cargando()

        return self._leer_grupos(limite)

    def _scroll_cargando(self, veces: int = 3) -> None:
        for _ in range(veces):
            try:
                self.page.mouse.wheel(0, 1400)
                time.sleep(0.8)
            except PlaywrightError:
                break

    def _leer_grupos(self, limite: int) -> list[GrupoFacebook]:
        vistos: dict[str, GrupoFacebook] = {}
        anclas = self.page.locator('div[role="main"] a[href*="/groups/"]')
        if anclas.count() == 0:
            anclas = self.page.locator('a[href*="/groups/"]')
        try:
            total = anclas.count()
        except PlaywrightError:
            return []

        # Bug 04-11-2026: con min(total, 200) solo se leían ~68 grupos (cada grupo tiene ~3 enlaces) y
        # "Mis grupos" quedaba incompleto. Ahora se leen todos los enlaces de la página.
        for i in range(min(total, 5000)):
            try:
                a = anclas.nth(i)
                href = a.get_attribute("href") or ""
                url_grupo = self._url_limpia(href)
                if not url_grupo or url_grupo in vistos:
                    continue
                nombre = (a.inner_text() or "").strip().split("\n")[0].strip()
                if not nombre:
                    continue
                vistos[url_grupo] = GrupoFacebook(nombre=nombre, url=url_grupo)
            except PlaywrightError:
                continue

        return list(vistos.values())[:limite]

    SLUGS_NO_GRUPO = {
        "feed",
        "joins",
        "discover",
        "create",
        "browse",
        "category",
        "invite",
        "unfollow",
        "search",
    }

    def _url_limpia(self, href: str) -> str:
        m = re.search(r"(https?://(?:www\.|m\.)?facebook\.com/groups/([A-Za-z0-9._-]+))", href or "")
        if not m:
            return ""
        slug = m.group(2).lower()
        if slug in self.SLUGS_NO_GRUPO:
            return ""
        return m.group(1)

    # ---------------------------------------------------------------- publicacion
    def _asegurar_actor(self) -> bool:
        actor = _actor_esperado()
        if not actor:
            return False

        limite = time.monotonic() + 10
        menu_abierto = False
        cambio_intentado = False
        while True:
            try:
                cookies = self._ctx.cookies("https://www.facebook.com")
                if {c["value"] for c in cookies if c["name"] == "i_user"} == {actor}:
                    return True
            except PlaywrightError:
                pass

            if not cambio_intentado:
                try:
                    if not menu_abierto:
                        encabezado = self.page.locator('[role="banner"], header')
                        for selector in (
                            'button:has-text("Cambiar")',
                            '[aria-label*="Cambiar cuenta" i]',
                            '[aria-label*="Cambiar" i]',
                        ):
                            boton = encabezado.locator(selector).first
                            if boton.is_visible():
                                boton.click(timeout=800)
                                menu_abierto = True
                                break
                    if menu_abierto:
                        nombre = _nombre_actor()
                        entradas = []
                        if nombre:
                            entradas.append(self.page.get_by_text(nombre, exact=True))
                        entradas.append(self.page.locator(f'a[href*="{actor}"]'))
                        for entradas_actor in entradas:
                            entrada = entradas_actor.first
                            if entrada.is_visible():
                                entrada.click(timeout=800)
                                cambio_intentado = True
                                self.page.keyboard.press("Escape")
                                menu_abierto = False
                                break
                except PlaywrightError:
                    pass

            restante = limite - time.monotonic()
            if restante <= 0:
                break
            time.sleep(min(0.25, restante))

        if menu_abierto:
            try:
                self.page.keyboard.press("Escape")
            except PlaywrightError:
                pass
        return False

    def publicar_en_grupo(
        self, url_grupo: str, texto: str, imagen: str | Path | list[str] = "", dejar_abierto: bool = True
    ) -> ResultadoFacebook:
        """Publica texto (y opcionalmente una o varias imágenes) en un grupo."""
        nombre = url_grupo.rstrip("/").split("/")[-1]
        try:
            self.page.goto(url_grupo, wait_until="domcontentloaded")
            time.sleep(2.0)
        except PlaywrightError as exc:
            return ResultadoFacebook(nombre, False, f"no se pudo abrir el grupo: {exc}")

        # 08-11-2026: Facebook ahora dice "Unirte al grupo" y, si pediste unirte, "Tu solicitud está pendiente".
        if self.page.locator('text=/Unir(se|te) al grupo|Join group/i').count() > 0:
            if self.page.locator('text=/solicitud est[áa] pendiente/i').count() > 0:
                return ResultadoFacebook(nombre, False, "aún no te aceptan en el grupo (solicitud pendiente)")
            return ResultadoFacebook(nombre, False, "tu cuenta no es miembro del grupo")

        # Regla de Percy (08-11-2026): solo grupos peruanos, sobre todo de Lima. Muchos grupos no dicen el
        # país en el nombre sino en la bienvenida o en "Información" (p. ej. "Este grupo ARGENTINO...").
        lugar = self._fuera_de_lima_por_descripcion()
        if lugar:
            return ResultadoFacebook(nombre, False, f"{FUERA_DE_LIMA}{lugar}")

        self._cerrar_bienvenida()
        actor = _actor_esperado() or "declarada en el monitor"
        error_actor = f"no se publicó: la sesión no actúa como la página {actor}; usa «Cambiar» a la página en el perfil"
        if not self._asegurar_actor():
            return ResultadoFacebook(nombre, False, error_actor)
        if not self._abrir_compositor():
            self.diagnostico("compositor")
            if dejar_abierto:
                return ResultadoFacebook(
                    nombre, False, "no se abrio el compositor; el grupo quedo abierto en el navegador"
                )
            return ResultadoFacebook(nombre, False, "no se abrio el compositor")

        if imagen:
            if not self._adjuntar_imagen(imagen):
                self.diagnostico("imagen")
                return ResultadoFacebook(nombre, False, "no se pudo adjuntar la imagen")

        if not self._escribir_texto(texto):
            self.diagnostico("texto")
            return ResultadoFacebook(nombre, False, "no se pudo escribir el texto")

        self.compositor_sigue_abierto = False
        if not self._asegurar_actor():
            return ResultadoFacebook(nombre, False, error_actor)
        if not self._publicar():
            self.diagnostico("publicar")
            if self.compositor_sigue_abierto:
                return ResultadoFacebook(
                    nombre, False, "se pulso Publicar pero no se confirmo (el cuadro siguio abierto)"
                )
            if dejar_abierto:
                return ResultadoFacebook(
                    nombre, False, "no se pudo pulsar Publicar; el grupo quedo abierto con el texto"
                )
            return ResultadoFacebook(nombre, False, "no se pudo pulsar Publicar")

        time.sleep(1.5)
        aviso_pendiente = self._quedo_pendiente()
        return ResultadoFacebook(
            nombre, True, self.ubicar_publicacion(url_grupo, texto)
            or ("pendiente de aprobacion del admin; sin foto" if aviso_pendiente else SIN_CONFIRMAR))

    def ubicar_publicacion(self, url_grupo: str, texto: str, intentos: int = 3, minutos: int = 20) -> str:
        """Busca lo recién enviado en «Tu contenido» del grupo y lo deja a la vista para la foto.

        Devuelve "publicado", "pendiente de aprobacion del admin" o "" si no aparece.
        """
        for intento in range(intentos):
            if intento:
                time.sleep(10)  # Facebook tarda en procesar el video
            for seccion, estado in (("my_pending_content", "pendiente de aprobacion del admin"),
                                    ("my_posted_content", "publicado")):
                try:
                    self.page.goto(f"{url_grupo.split('?')[0].rstrip('/')}/{seccion}", wait_until="domcontentloaded")
                    time.sleep(6)
                    tarjetas = self.page.locator("[aria-posinset]")
                    for i in range(min(tarjetas.count(), 5)):
                        if es_la_enviada(tarjetas.nth(i).inner_text(), texto, minutos):
                            tarjetas.nth(i).evaluate("e => { e.scrollIntoView(); window.scrollBy(0, -80); }")
                            time.sleep(2)
                            return estado
                except PlaywrightError:
                    continue
        return ""

    # ---------------------------------------------------------------- lectura de publicaciones del grupo
    def leer_publicaciones(self, limite: int = 5) -> list[str]:
        """Lee los textos de las últimas publicaciones del grupo actual (que ya está abierto).

        Devuelve una lista de textos (puede venir vacía si Facebook no los pinta todavía).
        No publica nada: solo lee, para elegir el video por tema como hace WhatsApp con sus mensajes.
        """
        try:
            crudos = self.page.evaluate(
                f"""() => {{
                    const nodos = [...document.querySelectorAll('div[role="article"]')];
                    return nodos.slice(0, {limite}).map((n) => {{
                        const texto = (n.innerText || '').trim();
                        return texto.length > 8 ? texto : '';
                    }}).filter(Boolean);
                }}"""
            )
        except PlaywrightError as exc:
            raise ErrorFacebook(f"no se pudieron leer las publicaciones del grupo: {exc}") from exc
        return crudos or []

    def _caja_texto(self):
        """Devuelve el cuadro de texto del compositor, o None."""
        for sel in SEL_CAJA:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0 and loc.is_visible(timeout=1200):
                    return loc
            except PlaywrightError:
                continue
        return None

    def _fuera_de_lima_por_descripcion(self) -> str:
        """Lee la bienvenida (si aparece) y la caja "Información" del grupo; devuelve el país/ciudad
        si dicen que el grupo es de fuera de Lima, o "" si no dicen nada o mencionan Lima."""
        try:
            from zona_lima import fuera_de_lima
            texto = self.page.evaluate("""() => {
              const partes = [];
              document.querySelectorAll('div[role="dialog"]').forEach(d => partes.push(d.innerText || ''));
              for (const h of document.querySelectorAll('h2, span')) {
                const t = (h.innerText || '').trim();
                if (t === 'Información' || t === 'About') {
                  let caja = h;
                  for (let i = 0; i < 6 && caja.parentElement; i++) caja = caja.parentElement;
                  partes.push((caja.innerText || '').slice(0, 800));
                  break;
                }
              }
              return partes.join('\\n').slice(0, 3000);
            }""") or ""
            return fuera_de_lima(texto)
        except Exception:  # noqa: BLE001 - si no se puede leer, se publica como siempre
            return ""

    def _cerrar_bienvenida(self) -> None:
        """La 1ª vez que entras a un grupo, Facebook muestra "te damos la bienvenida" encima del
        "Escribe algo…" y el compositor no abre (08-11-2026). Se cierra con su X."""
        try:
            dialogo = self.page.locator('div[role="dialog"]:has-text("bienvenida"), div[role="dialog"]:has-text("Welcome")').first
            if dialogo.count() == 0 or not dialogo.is_visible(timeout=800):
                return
            cerrar = dialogo.locator('[aria-label="Cerrar"], [aria-label="Close"]').first
            if cerrar.count() > 0:
                cerrar.click(timeout=3000)
            else:
                self.page.keyboard.press("Escape")
            time.sleep(1.0)
        except PlaywrightError:
            pass

    def _abrir_compositor(self) -> bool:
        """Abre el cuadro de 'Escribe algo...' del grupo."""
        for sel in SEL_DISPARADOR:
            try:
                loc = self.page.locator(sel).first
                if not loc.is_visible(timeout=1500):
                    continue
                loc.click(timeout=6000)
                for _ in range(20):
                    time.sleep(0.5)
                    if self._caja_texto() is not None:
                        return True
                return False
            except PlaywrightError:
                continue
        return self._caja_texto() is not None

    def _escribir_texto(self, texto: str) -> bool:
        loc = self._caja_texto()
        if loc is None:
            return False
        try:
            loc.click(timeout=5000)
            time.sleep(0.5)
            # Facebook a veces restaura un borrador: se limpia antes de escribir.
            self.page.keyboard.press("Control+A")
            self.page.keyboard.press("Delete")
            time.sleep(0.3)
            self.page.keyboard.type(texto, delay=3)
            time.sleep(0.5)
            escrito = (loc.inner_text() or "").strip()
            if len(escrito) < len(texto) * 0.8:
                return False
            return bool(escrito)
        except PlaywrightError:
            return False

    def _boton_publicar(self):
        for sel in SEL_PUBLICAR:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0:
                    return loc
            except PlaywrightError:
                continue
        return None

    def _adjuntar_imagen(self, imagen: str | Path | list[str]) -> bool:
        valores = imagen if isinstance(imagen, (list, tuple)) else [imagen]
        rutas = []
        for valor in valores:
            ruta = Path(valor)
            if not ruta.exists():
                return False
            # Sin esto Facebook marca el post como "Informacion de IA" (ver limpiar_metadata.py).
            try:
                ruta = limpiar(ruta)
            except (OSError, RuntimeError) as exc:
                print(f"     [aviso] no se pudo limpiar la metadata de la imagen: {exc}")
                return False
            rutas.append(str(ruta))
        if not rutas:
            return False
        try:
            inp = self.page.locator('div[role="dialog"] input[type="file"]').first
            if inp.count() == 0:
                try:
                    self._primero(SEL_FOTO, timeout_ms=6000).click(timeout=6000)
                    time.sleep(1.5)
                except (ErrorFacebook, PlaywrightTimeout, PlaywrightError):
                    pass
                inp = self.page.locator('div[role="dialog"] input[type="file"]').first
            if inp.count() == 0:
                inp = self.page.locator('input[type="file"]').first
            inp.set_input_files(rutas)
        except PlaywrightError:
            return False

        # Facebook procesa la imagen antes de habilitar "Publicar".
        for _ in range(90):
            btn = self._boton_publicar()
            if btn is None:
                time.sleep(2.0)
                return True
            try:
                if (btn.get_attribute("aria-disabled") or "").lower() != "true":
                    return True
            except PlaywrightError:
                return True
            time.sleep(1.0)
        return True

    def _publicar(self) -> bool:
        for _ in range(90):
            btn = self._boton_publicar()
            if btn is None:
                time.sleep(0.5)
                continue
            try:
                if (btn.get_attribute("aria-disabled") or "").lower() == "true":
                    time.sleep(0.5)
                    continue
                btn.click(timeout=8000)
                for _ in range(60):
                    time.sleep(0.5)
                    if self._caja_texto() is None:
                        return True
                # Se pulso pero el compositor sigue abierto: NO se da por publicado.
                self.compositor_sigue_abierto = True
                return False
            except PlaywrightError:
                return False
        return False

    def _quedo_pendiente(self, segundos: float = 6.0) -> bool:
        """True si Facebook avisa que la publicacion espera la aprobacion de un admin."""
        patron = re.compile(
            r"(est[áa]|qued[óo]) pendiente|pendiente de aprobaci|para que la revisen|"
            r"enviad[oa] a (los )?administradores|is pending|admins? (will )?review", re.I)
        fin = time.time() + segundos
        while time.time() < fin:
            try:
                if self.page.get_by_text(patron).first.is_visible(timeout=500):
                    return True
            except PlaywrightError:
                pass
            time.sleep(0.5)
        return False

    # ---------------------------------------------------------------- borrado
    def borrar_articulo(self, articulo) -> bool:
        """Abre el menu de una publicacion del feed y la borra."""
        try:
            menu = None
            for sel in (
                'div[role="button"][aria-haspopup="menu"]',
                'div[aria-label^="Acciones para la publicaci"]',
                'div[aria-label="Más opciones"]',
            ):
                loc = articulo.locator(sel)
                if loc.count() > 0:
                    menu = loc.last
                    break
            if menu is None:
                return False
            menu.click(timeout=5000)
            time.sleep(1.2)

            opcion = None
            for texto in ("Eliminar publicación", "Mover a la papelera", "Eliminar publicacion"):
                loc = self.page.locator(f'div[role="menuitem"]:has-text("{texto}")').first
                if loc.count() > 0 and loc.is_visible(timeout=800):
                    opcion = loc
                    break
            if opcion is None:
                loc = self.page.locator('div[role="menuitem"]').filter(
                    has_text=re.compile(r"Eliminar|papelera", re.I)
                ).first
                if loc.count() > 0:
                    opcion = loc
            if opcion is None:
                self.page.keyboard.press("Escape")
                return False

            opcion.click(timeout=5000)
            time.sleep(1.5)

            for texto in ("Mover a la papelera", "Eliminar publicación", "Mover", "Eliminar"):
                loc = self.page.locator(
                    f'div[role="dialog"] div[role="button"]:has-text("{texto}")'
                ).last
                if loc.count() > 0 and loc.is_visible(timeout=800):
                    loc.click(timeout=5000)
                    break
            time.sleep(2.5)
            return True
        except PlaywrightError:
            try:
                self.page.keyboard.press("Escape")
            except PlaywrightError:
                pass
            return False
