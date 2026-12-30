import http.client
import io
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from html import escape

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(BASE)
sys.path.insert(0, PROJECT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from avisos.models import Aviso
from cuentas.management.commands.usuarios_activos import filas_activas
from cuentas.models import Usuario, normalizar_celular
from publicidad import reporte as reporte_leads
from publicidad import horas_pico
from publicidad import pesos as publicidad_pesos
from directorio import carga_manual
from directorio.models import Perfil, Zona
from django.db.models import Count, Q
from django.utils import timezone
from sitio.models import Actualizacion, Configuracion

sys.path.insert(0, BASE)
import envio_leads  # noqa: E402

NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
VIGILAR = os.path.join(PROJECT, "scripts", "vigilar_actualizacion.ps1")
PY = os.path.join(PROJECT, ".venv", "Scripts", "python.exe")
TG_LIMIT = 3800
CELULAR = re.compile(r"(?<!\d)(?:\+?51[\s.\-]?)?9(?:[\s.\-]?\d){8}(?!\d)")


def cargar_env(ruta=None):
    datos = {}
    ruta = ruta or os.path.join(BASE, ".env")
    if not os.path.isfile(ruta):
        return datos
    with open(ruta, encoding="utf-8-sig") as archivo:
        for linea in archivo:
            if "=" not in linea or linea.lstrip().startswith("#"):
                continue
            clave, valor = linea.split("=", 1)
            datos[clave.strip()] = valor.strip().strip('"').strip("'")
    return datos


CFG = cargar_env()
NUBE = cargar_env(os.path.join(PROJECT, ".env.nube"))
TOKEN = CFG.get("TELEGRAM_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}/"
ARCHIVO = f"https://api.telegram.org/file/bot{TOKEN}/"
OWNER_ID = int(CFG.get("OWNER_ID", "775220441"))
OPENCODE = CFG.get("OPENCODE_PATH", "opencode")
LOCAL_URL = CFG.get("LOCAL_URL", "http://127.0.0.1:8100")
PROD_URL = CFG.get("PROD_URL", "https://www.chambatex.pe")
ADMIN_RUTA = CFG.get("ADMIN_RUTA", "panel-7385270d0317")
MONITOR_ACCOUNT = CFG.get("MONITOR_ACCOUNT", "")
ESTADO_PATH = os.path.join(BASE, "estado.json")
LOG_PATH = os.path.join(BASE, "bot.log")
LATIDO_PATH = os.path.join(BASE, "latido.json")

# Aviso automático por WhatsApp al confirmar una verificación desde Telegram (Percy 28-12-2026).
VERIFICAR_WA_ACTIVO = CFG.get("VERIFICAR_WA_ACTIVO", "1").strip().lower() not in ("0", "no", "false", "off")
VERIFICAR_WA_MARCA = CFG.get("VERIFICAR_WA_MARCA", "Hipertex")
VERIFICAR_WA_TEXTO = CFG.get(
    "VERIFICAR_WA_TEXTO",
    "Hola, te confirmamos que tu cuenta de ChambaTex ya se encuentra verificada ✅. "
    "Ya puedes usar tu cuenta normalmente en www.chambatex.pe. Si tienes dudas, escríbenos por aquí.",
)
VERIFICAR_WA_TOPE_DIA = 20
# Propuestas de verificación detectadas por monitor-scraping en el WhatsApp de atención.
PROPUESTAS_VERIFICAR = CFG.get("PROPUESTAS_VERIFICAR") or os.path.join(BASE, "propuestas_verificar.jsonl")


def cargar_registro_cuentas():
    """Carga el registro de cuentas del monitor-scraping (fuente unica de cuentas/alias/nicho).
    Devuelve {"cuentas": [...]} para obtener_config_cuenta/obtener_cuentas_por_nicho.
    Si no existe o falla, devuelve {"cuentas": []} (nunca rompe el bot)."""
    ruta = os.path.join(PROJECT, "..", "monitor-scraping", "datos", "registro_cuentas.json")
    try:
        with open(ruta, encoding="utf-8") as archivo:
            datos = json.load(archivo)
        cuentas = datos.get("cuentas") or []
        return {"cuentas": cuentas}
    except FileNotFoundError:
        return {"cuentas": []}
    except Exception:
        return {"cuentas": []}


NICHO_GLOBAL = CFG.get("NICHO_GLOBAL", "textil")

def obtener_config_cuenta(alias_o_id):
    """Obtener la configuración de una cuenta por su alias o ID."""
    if not alias_o_id:
        return None
    registro = cargar_registro_cuentas()["cuentas"]
    for cuenta in registro:
        alias_match = alias_o_id in cuenta.get("alias", [])
        id_match = cuenta.get("id") == alias_o_id
        if alias_match or id_match:
            return cuenta
    return None

def obtener_cuentas_por_nicho(nicho=NICHO_GLOBAL):
    """Obtener todas las cuentas activas de un nicho (para escuchar todas del mismo nicho)."""
    registro = cargar_registro_cuentas()["cuentas"]
    resultado = []
    for cuenta in registro:
        if (cuenta.get("nicho_cuenta") or "") == nicho:
            if cuenta.get("activa") and cuenta.get("lector", {}).get("habilitado"):
                resultado.append(cuenta)
    return resultado

def obtener_rhythmocuenta(alias_o_id):
    """Obtener el ritmo de publicación de una cuenta."""
    cuenta = obtener_config_cuenta(alias_o_id)
    if not cuenta:
        return None
    ritmo = cuenta.get("ritmo", {})
    return ritmo

def obtener_pausa_publicaciones(alias_o_id):
    """Obtener el estado de pausa de una cuenta desde su registro."""
    cuenta = obtener_config_cuenta(alias_o_id)
    if not cuenta:
        return {"activa": False}
    pausas = cuenta.get("pausa_publicaciones", {"activa": False})
    if pausas is None:
        pausas = {"activa": False}
    return pausas

def obtener_perfil_cuenta(alias_o_id):
    """Obtener el perfil de una cuenta."""
    cuenta = obtener_config_cuenta(alias_o_id)
    if not cuenta:
        return None
    return cuenta.get("perfil", {})

FOTOS = {}

def log(texto):
    with open(LOG_PATH, "a", encoding="utf-8") as archivo:
        archivo.write(f"{timezone.now():%Y-%m-%d %H:%M:%S} {texto}\n")


def escribir_latido(estado, errores=0):
    temporal = LATIDO_PATH + ".tmp"
    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump({
            "utc": timezone.now().isoformat(),
            "estado": estado,
            "errores": errores,
            "pid": os.getpid(),
        }, archivo)
    os.replace(temporal, LATIDO_PATH)


def esc(texto):
    return escape(str(texto), quote=False)


def leer_estado():
    if not os.path.isfile(ESTADO_PATH):
        return {}
    try:
        with open(ESTADO_PATH, encoding="utf-8") as archivo:
            return json.load(archivo)
    except (OSError, ValueError):
        return {}


ESTADO = leer_estado()
ESPERA_MAX = 10 * 60  # segundos que el bot espera la respuesta a «Verificar»/«Buscar»


def guardar_estado():
    temporal = ESTADO_PATH + ".tmp"
    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(ESTADO, archivo, ensure_ascii=False, indent=2)
    os.replace(temporal, ESTADO_PATH)


def entorno_nube():
    entorno = os.environ.copy()
    if not NUBE.get("PROD_REF"):
        return entorno
    entorno["DATABASE_URL"] = (
        f"postgresql://postgres.{NUBE['PROD_REF']}:{NUBE.get('PROD_DB_PASSWORD', '')}"
        f"@{NUBE.get('PROD_POOLER', '')}:5432/postgres?sslmode=require")
    entorno["PYTHONUTF8"] = "1"
    return entorno


def manage_nube(*argumentos):
    if not NUBE.get("PROD_REF"):
        return ""
    try:
        resultado = subprocess.run(
            [PY, "manage.py", *argumentos], cwd=PROJECT, env=entorno_nube(),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60, creationflags=NO_WINDOW)
        if resultado.returncode:
            log(f"manage nube {argumentos[0]} falló: {(resultado.stderr or '').strip()[-200:]}")
            return ""
        lineas = (resultado.stdout or "").strip().splitlines()
        return lineas[-1] if lineas else ""
    except Exception as error:
        log(f"manage nube {argumentos[0]} falló: {type(error).__name__}")
        return ""


class ConexionIPv4HTTPS(http.client.HTTPSConnection):
    def connect(self):
        familia, tipo, proto, _canon, direccion = socket.getaddrinfo(
            self.host, self.port, socket.AF_INET, socket.SOCK_STREAM)[0]
        red = socket.socket(familia, tipo, proto)
        try:
            red.settimeout(self.timeout)
            red.connect(direccion)
            if self._tunnel_host:
                self.sock = red
                self._tunnel()
                self.sock = self._context.wrap_socket(red, server_hostname=self._tunnel_host)
            else:
                self.sock = self._context.wrap_socket(red, server_hostname=self.host)
        except Exception:
            red.close()
            raise


class ManejadorIPv4HTTPS(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(ConexionIPv4HTTPS, req, context=self._context,
                            check_hostname=self._check_hostname)


ABRIDOR_IPV4 = urllib.request.build_opener(ManejadorIPv4HTTPS)


def abrir_telegram(peticion, timeout):
    try:
        return ABRIDOR_IPV4.open(peticion, timeout=timeout)
    except (socket.gaierror, OSError, urllib.error.URLError):
        return urllib.request.urlopen(peticion, timeout=timeout)


def tg(method, params=None, timeout=60):
    if not TOKEN:
        return None
    datos = json.dumps(params or {}, ensure_ascii=False).encode("utf-8")
    peticion = urllib.request.Request(API + method, data=datos, headers={"Content-Type": "application/json"})
    for intento in range(3):
        try:
            with abrir_telegram(peticion, timeout=timeout) as respuesta:
                resultado = json.loads(respuesta.read().decode("utf-8"))
            if not resultado.get("ok"):
                log(f"Telegram {method}: {resultado.get('description', 'sin detalle')}")
                return None
            return resultado["result"]
        except urllib.error.HTTPError as error:
            # 4xx (p. ej. «message is not modified» al tocar Recargar sin cambios) no se arregla
            # reintentando: antes bloqueaba el bot ~3 s y no respondía (council 01-12-2026).
            if 400 <= error.code < 500:
                try:
                    detalle = json.loads(error.read().decode("utf-8")).get("description", "")
                except Exception:  # noqa: BLE001
                    detalle = ""
                if "not modified" not in detalle:
                    log(f"Telegram {method}: {error.code} {detalle[:120]}")
                return None
            if intento == 2:
                log(f"Telegram {method} falló: HTTPError {error.code}")
                return None
            time.sleep(2 ** intento)
        except Exception as error:
            if intento == 2:
                log(f"Telegram {method} falló: {type(error).__name__}")
                return None
            time.sleep(2 ** intento)


def boton(texto, dato):
    return {"text": texto, "callback_data": dato}


MAIN_KB = {
    "keyboard": [
        [{"text": "🤖 Instrucción"}, {"text": "📊 Estado"}],
        [{"text": "🔄 Actualizar"}, {"text": "📈 Progreso"}],
        [{"text": "➕ Cargar lead"}, {"text": "🔎 Buscar"}],
        [{"text": "📁 Fichas"}, {"text": "📣 Avisos"}],
        [{"text": "👥 Usuarios"}, {"text": "✅ Verificar"}],
        [{"text": "⏰ Horas pico"}, {"text": "👀 Visitas hoy"}],
        [{"text": "📤 Enviar leads"}, {"text": "⚙️ Más"}],
        [{"text": "📥 Leads buzón central"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Escribe una instrucción para ChambaTex…",
}

COMANDOS = [
    {"command": "start", "description": "Abrir el menú"},
    {"command": "menu", "description": "Abrir el menú"},
    {"command": "ayuda", "description": "Cómo usar el bot"},
    {"command": "estado", "description": "PC, latido y fecha de los leads"},
    {"command": "reporte", "description": "Leads por hora de los últimos 7 días"},
    {"command": "pico", "description": "Horas pico por red y a qué hora lanzar"},
    {"command": "visitas", "description": "Personas distintas que entraron hoy a la web"},
    {"command": "frecuencia", "description": "Cada cuánto se cargan solos los leads"},
    {"command": "lanzar", "description": "Lanzar publicidad (video por tema o peso)"},
    {"command": "actualizar", "description": "Pedir carga de leads"},
    {"command": "progreso", "description": "Ver porcentaje de la carga"},
    {"command": "lead", "description": "Cargar un lead a mano"},
    {"command": "leads_buzon", "description": "Leads del buzón central (nicho textil)"},
    {"command": "sincronizar_buzon", "description": "Sincronizar leads del buzón central"},
    {"command": "enviar", "description": "Mandar leads por WhatsApp a un número"},
    {"command": "buscar", "description": "Buscar fichas por texto"},
    {"command": "fichas", "description": "Contar fichas"},
    {"command": "avisos", "description": "Contar avisos"},
    {"command": "usuarios", "description": "Últimas cuentas creadas"},
    {"command": "activos", "description": "Usuarios más activos y WhatsApp para preguntarles"},
    {"command": "verificar", "description": "Confirmar el celular de una cuenta"},
    {"command": "clave", "description": "Dar contraseña temporal a quien no puede entrar"},
    {"command": "cancelar", "description": "Cancelar la acción en curso"},
    {"command": "logs", "description": "Últimas líneas del registro"},
    {"command": "admin", "description": "Enlaces del panel"},
    {"command": "nuevo", "description": "Nueva conversación con el agente"},
    {"command": "detener", "description": "Detener al agente"},
]

REMOTE_PROMPT = (
    "El usuario te habla desde Telegram en su celular; no ve tu terminal. Trabajas en la carpeta ChambaTex. "
    "Responde en español, breve y claro para pantalla de celular (sin tablas anchas). "
    "Si lanzas algo que debe seguir corriendo, usa Start-Process y verifica que responda antes de contestar. "
    "No reveles tokens, contraseñas ni números de celular. No despliegues ni migr bases de datos sin permiso."
)


def enviar(chat, texto, teclado=None, html=False):
    """Devuelve el id del último mensaje (el agente lo edita para mostrar el avance)."""
    partes = [str(texto)[i:i + TG_LIMIT] for i in range(0, len(str(texto)), TG_LIMIT)] or [""]
    enviado = None
    for indice, parte in enumerate(partes):
        datos = {"chat_id": chat, "text": parte}
        if html:
            datos["parse_mode"] = "HTML"
        if teclado and indice == len(partes) - 1:
            datos["reply_markup"] = teclado
        enviado = tg("sendMessage", datos, timeout=20)
    return (enviado or {}).get("message_id")


def editar(chat, mensaje, texto, teclado=None, html=False):
    datos = {"chat_id": chat, "message_id": mensaje, "text": str(texto)[:TG_LIMIT]}
    if html:
        datos.update(parse_mode="HTML")
    if teclado and "inline_keyboard" in teclado:  # al editar, Telegram rechaza el teclado fijo (MAIN_KB)
        datos["reply_markup"] = teclado
    return tg("editMessageText", datos, timeout=20)


def escribiendo(chat):
    tg("sendChatAction", {"chat_id": chat, "action": "typing"}, timeout=10)


def responder(callback_id, aviso=None):
    datos = {"callback_query_id": callback_id}
    if aviso:
        datos["text"] = aviso
    tg("answerCallbackQuery", datos, timeout=10)


def duracion(segundos):
    minutos, seg = divmod(int(segundos), 60)
    return f"{minutos} min {seg} s" if minutos else f"{seg} s"


class Agente:
    def __init__(self):
        self.proc = None
        self.detenido = False

    @property
    def ocupado(self):
        return self.proc is not None and self.proc.poll() is None

    def pedir(self, chat, instruccion):
        if self.ocupado:
            enviar(chat, "⏳ ChambaTex todavía está con la instrucción anterior.",
                   {"inline_keyboard": [[boton("🛑 Detener", "a:stop")]]})
            return
        threading.Thread(target=self._correr, args=(chat, instruccion), daemon=True).start()

    def _correr(self, chat, instruccion):
        sid = ESTADO.get("session_id", "")
        pregunta = instruccion if sid else f"[Contexto: {REMOTE_PROMPT}]\n\n{instruccion}"
        comando = [OPENCODE, "run", pregunta, "--format", "json", "--dir", PROJECT, "--auto"]
        if sid:
            comando += ["--session", sid]
        ruta = os.path.join(BASE, "agente_salida.json")
        with open(ruta, "w+b") as salida:
            try:
                self.proc = subprocess.Popen(comando, cwd=PROJECT, stdout=salida, stderr=salida,
                                             stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            except Exception as error:
                self.proc = None
                enviar(chat, f"❌ No pude lanzar el agente: {type(error).__name__}")
                return
            self.detenido = False
            inicio = time.time()
            aviso = enviar(chat, "⏳ ChambaTex está trabajando…",
                           {"inline_keyboard": [[boton("🛑 Detener", "a:stop")]]})
            ultimo = 0
            while self.proc.poll() is None:
                escribiendo(chat)
                time.sleep(4)
                transcurrido = int(time.time() - inicio)
                if aviso and transcurrido - ultimo >= 30:
                    editar(chat, aviso, f"⏳ ChambaTex trabajando · {duracion(transcurrido)}")
                    ultimo = transcurrido
                if transcurrido > 3600:
                    self.detener()
                    enviar(chat, "⏱️ Tardó más de 1 h y lo detuve.")
            with open(ruta, "rb") as leido:
                crudo = leido.read().decode("utf-8", "replace")
            self.proc = None
        texto, nuevo_sid, error = "", "", ""
        for linea in crudo.splitlines():
            try:
                evento = json.loads(linea)
            except ValueError:
                continue
            if not isinstance(evento, dict):
                continue
            nuevo_sid = evento.get("sessionID") or nuevo_sid
            parte = evento.get("part") or {}
            if evento.get("type") == "text":
                texto = (texto + "\n\n" + str(parte.get("text") or "")).strip()
            elif evento.get("type") == "error":
                fallo = parte.get("error") or evento.get("error") or "error"
                error = str(fallo.get("message") if isinstance(fallo, dict) else fallo)
        if nuevo_sid:
            ESTADO["session_id"] = nuevo_sid
            guardar_estado()
        if self.detenido:
            editar(chat, aviso, f"🛑 Detenido · {duracion(time.time() - inicio)}")
            return
        if error or not texto:
            editar(chat, aviso, "⚠️ Terminó sin respuesta")
            enviar(chat, error or crudo[-2000:] or "Sin detalle.")
            return
        editar(chat, aviso, f"✅ Listo · {duracion(time.time() - inicio)}")
        enviar(chat, texto, MAIN_KB)

    def detener(self):
        if not self.ocupado:
            return False
        self.detenido = True
        subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                       capture_output=True, creationflags=NO_WINDOW)
        return True


AGENTE = Agente()


def panel_agente():
    sid = ESTADO.get("session_id", "")
    estado = "🟢 conversación abierta" if sid else "⚪ conversación nueva"
    texto = ("<b>🤖 ChambaTex · agente</b>\n\n"
             f"📂 <code>{esc(PROJECT)}</code>\n{estado}\n\n"
             "Escribe cualquier instrucción y se la paso a OpenCode en esta carpeta.")
    filas = [[boton("🆕 Nueva conversación", "a:nuevo")],
             *([[boton("🛑 Detener", "a:stop")]] if AGENTE.ocupado else []),
             [boton("📊 Estado", "a:estado"), boton("⚙️ Más", "a:mas")]]
    return texto, {"inline_keyboard": filas}


def panel_mas():
    return "<b>⚙️ Menú completo</b>", {"inline_keyboard": [
        [boton("📊 Estado", "a:estado"), boton("📈 Progreso", "a:progreso")],
        [boton("🔄 Actualizar", "a:actualizar"), boton("➕ Cargar lead", "a:lead")],
        [boton("📤 Enviar leads por WhatsApp", "lw:nuevo")],
        [boton("🔎 Buscar", "a:buscar"), boton("📁 Fichas", "a:fichas")],
        [boton("📣 Avisos", "a:avisos"), boton("📜 Logs", "a:logs")],
        [boton("⏱️ Frecuencia de carga", "a:frecuencia")],
        [boton("👥 Usuarios", "a:usuarios"), boton("✅ Verificar celular", "v:pedir")],
        [boton("Más activos", "a:activos"), boton("🔑 Contraseña temporal", "k:pedir")],
        [boton("❓ Ayuda", "a:ayuda"), boton("🔗 Admin", "a:admin")],
        [boton("🔙 Menú", "a:menu")],
    ]}


def texto_ultima_actualizacion():
    dato = manage_nube("actualizacion", "ultima")
    if not dato:
        act = Actualizacion.objects.filter(
            estado=Actualizacion.Estado.OK, fin__isnull=False
        ).order_by("-fin").first()
        if act is None:
            return "Todavía no hay cargas correctas."
        return f"{timezone.localtime(act.fin):%d/%m/%Y %H:%M} · {act.resumen or act.etapa}"[:180]
    if dato == "NADA":
        return "Todavía no hay cargas correctas."
    fecha, _, resumen = dato.partition("|")
    return f"{fecha} · {resumen}"[:180] if resumen else fecha


def texto_estado():
    conf = Configuracion.objects.filter(pk=1).first()
    latido = conf.pc_latido if conf else None
    if latido is None:
        pc = "⚪ La PC todavía no dio señal"
    elif (timezone.now() - latido).total_seconds() <= 1200:
        pc = "🟢 PC prendida"
    else:
        pc = f"🔴 PC sin señal desde {timezone.localtime(latido):%d/%m %H:%M}"
    dato = manage_nube("actualizacion", "consultar")
    if not dato or dato == "NADA":
        carga = "Todavía no hay cargas."
    else:
        pk, estado, progreso, etapa, nombre = dato.split("|", 4)
        carga = f"#{pk} · {nombre} · {progreso}% · {etapa or 'sin etapa'}"
    return (f"<b>📊 Estado de ChambaTex</b>\n\n{pc}\n"
            f"🧵 {Perfil.objects.count():,} fichas · 📣 {Aviso.objects.count():,} avisos\n\n"
            f"<b>Última actualización de leads</b>\n{esc(texto_ultima_actualizacion())}\n\n"
            f"<b>Última carga</b>\n{esc(carga)}")


def cmd_menu(chat, _=""):
    enviar(chat, "<b>✅ Menú listo</b>\nElige un botón o escribe una instrucción.", MAIN_KB, html=True)


def cmd_ayuda(chat, _=""):
    enviar(chat, "<b>❓ Cómo usarme</b>\n\n"
           "Escribe cualquier pedido en lenguaje natural y OpenCode lo ejecuta en la carpeta ChambaTex.\n"
           "Los botones de abajo son atajos: estado, usuarios, verificar celular, progreso, actualizar leads, cargar un lead, buscar y ver logs.\n"
           "Para confirmar un celular: /verificar 9xxxxxxxx y ✅ Marcar verificado. No hace falta entrar al Admin.\n"
           "Si alguien no puede entrar: /clave 9xxxxxxxx le da una contraseña temporal (24 h).\n"
           "Solo obedezco a Percy.\n"
           "Para empezar de cero: /nuevo. Para frenar al agente: /detener.", MAIN_KB, html=True)


def cmd_estado(chat, _=""):
    enviar(chat, texto_estado(), {"inline_keyboard": [[boton("🔄 Actualizar", "a:actualizar"),
                                                         boton("📈 Progreso", "a:progreso")]]}, html=True)


def cmd_reporte(chat, _=""):
    pedidos = reporte_leads.leads_de_la_semana()
    conteo = reporte_leads.conteo_por_hora(pedidos)
    hoy = timezone.localdate()
    total_hoy = sum(1 for m in pedidos if timezone.localtime(m).date() == hoy)
    texto = reporte_leads.formatear_reporte(
        conteo=conteo, total_semana=len(pedidos), total_hoy=total_hoy)
    enviar(chat, texto, MAIN_KB)


def teclado_pico(vista):
    hoy = "✅ Hoy" if vista == "hoy" else "📅 Hoy"
    catorce = "✅ 14 días" if vista == "14" else "🗓️ 14 días"
    return {"inline_keyboard": [
        [boton(hoy, "pico:hoy"), boton(catorce, "pico:14")],
        [boton("🔄 Recargar", f"pico:{vista}"), boton("📣 Lanzar ahora", "a:lanzar")],
    ]}


def cmd_pico(chat, argumento="", mid=None, vista="hoy"):
    """Horas pico de leads por red (Facebook, WhatsApp, TikTok) y hora sugerida de lanzamiento."""
    if str(argumento).strip().lower() in ("14", "14d", "14 dias", "14 días"):
        vista = "14"
    try:
        texto = horas_pico.reporte(vista)
    except Exception as exc:  # noqa: BLE001
        log(f"horas pico falló: {exc}")
        texto = "No pude leer los leads del monitor ahora. Prueba en un momento."
    if mid:
        editar(chat, mid, texto, teclado_pico(vista), html=True)
    else:
        enviar(chat, texto, teclado_pico(vista), html=True)


ORIGEN_VISITA = {"directo": "Directo / enlace guardado", "facebook": "Facebook", "whatsapp": "WhatsApp",
                 "tiktok": "TikTok", "instagram": "Instagram", "google": "Google", "otro": "Otros sitios"}


def cmd_visitas(chat, _="", mid=None):
    """Personas distintas que entraron hoy a www.chambatex.pe (sin Percy ni su conexión)."""
    crudo = manage_nube("visitas_hoy")
    try:
        d = json.loads(crudo)
    except (TypeError, ValueError):
        enviar(chat, "⚠️ No pude leer las visitas de la web ahora. Prueba en un momento.", MAIN_KB)
        return
    n, ayer = d["visitantes"], d.get("ayer", 0)
    lineas = [f"<b>👀 Visitas de hoy</b> · hasta las {esc(d.get('hora', ''))}",
              f"<b>{n} personas distintas</b> entraron a www.chambatex.pe (ayer en todo el día: {ayer})"]
    if n:
        _por_video = d.get("por_video") or []
        lineas_video = [f"• {esc(ORIGEN_VISITA.get(o, o))} · {esc(ETIQUETAS_VIDEO.get(c, c))}: {k}" for o, c, k in _por_video]
        lineas.append(f"📱 {d['movil']} desde celular · 👤 {d['con_cuenta']} con cuenta · "
                      f"🆕 {d['registrados']} se registraron hoy")
        origenes = sorted(d["por_origen"].items(), key=lambda par: -par[1])
        lineas += ["", "<b>De dónde llegaron</b>"]
        lineas += [f"• {esc(ORIGEN_VISITA.get(o, o))}: {c}" for o, c in origenes]
        if lineas_video:  # enlaces cortos /w/ y /f/ de la publicidad (02-12-2026)
            lineas += ["", "<b>🎬 Por video de la publicidad</b>"] + lineas_video
        if d.get("por_hora"):
            hora, cuantos = max(d["por_hora"].items(), key=lambda par: (par[1], -int(par[0])))
            lineas += ["", f"⏰ Hora con más visitas: {int(hora):02d}:00 ({cuantos})"]
        embudo = [fila for fila in d.get("embudo") or [] if isinstance(fila, list) and len(fila) == 3]
        if embudo:  # Claude 02-12-2026: dónde se van los nuevos (Percy: «¿no los estamos espantando?»)
            lineas += ["", "<b>🪜 Hasta dónde llegaron</b>", f"• Entraron a la web: {n}"]
            lineas += [f"• {esc(etiqueta)}: {cuantos}" for _, etiqueta, cuantos in embudo]
        if d.get("paginas"):
            lineas += ["", "<b>Por dónde entraron</b>"]
            lineas += [f"• {esc(p)}: {c}" for p, c in d["paginas"][:5]]
    else:
        lineas.append("Todavía nadie hoy (o el contador recién se activó).")
    lineas += ["", "<i>Cuenta 1 por persona al día (conexión + navegador). No cuenta robots, ni a ti ni a "
               f"quien use tu misma conexión hoy ({d.get('excluidos_equipo', 0)} visitas excluidas).</i>"]
    teclado = {"inline_keyboard": [[boton("🔄 Recargar", "a:visitas"), boton("⏰ Horas pico", "a:pico")]]}
    texto = "\n".join(lineas)
    if mid:
        editar(chat, mid, texto, teclado, html=True)
    else:
        enviar(chat, texto, teclado, html=True)


ETIQUETAS_VIDEO = {
    "clientes": "Clientes: necesitan taller",
    "maquinista": "Maquinistas: buscan trabajo",
    "personal": "Talleres: buscan personal",
    "maquinas_compra": "Comprar máquina",
    "maquinas_venta": "Vender máquina",
}


# TikTok dentro de /lanzar (Percy 21-12-2026): usa la skill tiktok-chambatex, cuenta del monitor por negocio.
TIKTOK_SUBIR = os.path.join(os.path.expanduser("~"), ".claude", "skills", "tiktok-chambatex", "tiktok_subir.py")
TIKTOK_NEGOCIO = os.environ.get("CHAMBATEX_TIKTOK_NEGOCIO", "ChambaTex")


def menu_tiktok(chat, mensaje, video_id=""):
    videos = {v.get("id"): v for v in publicidad_pesos.cargar_videos()}
    if video_id not in videos:
        texto = "<b>🎵 TikTok de ChambaTex</b>\n\n¿Qué video subo? Se publica ya, con su descripción y www.chambatex.pe."
        filas = [[boton(f"🎬 {ETIQUETAS_VIDEO.get(vid, 'Presentación general' if vid == 'presentacion' else vid)}",
                        f"lanz:tk:{vid}")] for vid in videos]
        filas.append([boton("❌ Cancelar", "lanz:x")])
    else:
        etiqueta = ETIQUETAS_VIDEO.get(video_id, "Presentación general" if video_id == "presentacion" else video_id)
        texto = (f"<b>🎵 TikTok de ChambaTex</b>\n\nVideo: {esc(etiqueta)}\nSe publica ahora en la cuenta TikTok "
                 "del monitor, sin etiqueta de IA. Tarda ~2-5 min (más si hay que abrir la sesión).")
        filas = [[boton("🚀 Publicar en TikTok", f"lanz:tkok:{video_id}")],
                 [boton("🖥 Probar sin publicar", f"lanz:tksim:{video_id}"), boton("❌ Cancelar", "lanz:x")]]
    if editar(chat, mensaje, texto, {"inline_keyboard": filas}, html=True) is None:
        enviar(chat, texto, {"inline_keyboard": filas}, html=True)


def lanzar_tiktok(chat, mensaje, video_id, prueba):
    videos = {v.get("id"): v for v in publicidad_pesos.cargar_videos()}
    video = videos.get(video_id)
    if not video:
        enviar(chat, f"⚠️ No conozco el video «{esc(video_id)}».", MAIN_KB, html=True)
        return
    interprete = PY if os.path.exists(PY) else (shutil.which("python") or "python")
    argumentos = [interprete, TIKTOK_SUBIR, "--negocio", TIKTOK_NEGOCIO, "--abrir-sesion",
                  "--video", os.path.join(PROJECT, video["ruta"]), "--texto-clave", video_id, "--cuando", "ahora"]
    if prueba:
        argumentos.append("--prueba")
    salida = os.path.join(PROJECT, "publicidad", "logs", f"tiktok_bot_{timezone.now():%Y%m%d}.log")
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    entorno = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        archivo = open(salida, "a", encoding="utf-8", errors="replace")
        inicio = archivo.tell()
        proceso = subprocess.Popen(argumentos, cwd=PROJECT, stdin=subprocess.DEVNULL, stdout=archivo,
                                   stderr=archivo, env=entorno, creationflags=NO_WINDOW | DETACHED_PROCESS)
        archivo.close()
        log(f"lanzar tiktok: {' '.join(argumentos)}")
    except Exception as error:
        enviar(chat, f"No pude lanzar TikTok: {esc(error)}", MAIN_KB, html=True)
        return
    texto = ("🖥 Probando" if prueba else "🎵 Publicando") + " en TikTok. Te aviso por aquí cuando termine."
    if editar(chat, mensaje, texto, None, html=True) is None:
        enviar(chat, texto, MAIN_KB, html=True)

    def vigilar():
        codigo = proceso.wait()
        try:
            with open(salida, encoding="utf-8", errors="replace") as f:
                f.seek(inicio)
                lineas = [linea.rstrip() for linea in f if linea.strip()]
        except OSError:
            lineas = []
        detalle = "\n".join(lineas[-5:])[-1200:]
        if codigo == 0:
            enviar(chat, ("✅ Prueba de TikTok OK (no se publicó nada)." if prueba else
                          "✅ Publicado en TikTok. La captura llegó como constancia.") + f"\n<pre>{esc(detalle)}</pre>",
                   MAIN_KB, html=True)
        else:
            log(f"tiktok terminó con error (código {codigo})")
            enviar(chat, f"⚠️ TikTok se detuvo (código {codigo}). Revisa:\n<pre>{esc(detalle)}</pre>",
                   {"inline_keyboard": [[boton("🔁 Reintentar", f"lanz:tk:{video_id}")]]}, html=True)
    threading.Thread(target=vigilar, daemon=True).start()


# Publicidad por el monitor (Percy 24-12-2026: nada de Hipertex, todo sale del monitor): él elige la cuenta,
# el grupo y el video, y cuida los descansos y topes para que no bloqueen las cuentas.
MONITOR_URL = CFG.get("MONITOR_URL", "http://127.0.0.1:8095")
MONITOR_MARCA = CFG.get("MONITOR_MARCA", "ChambaTex")
MONITOR_DIR = os.path.join(PROJECT, "..", "monitor-scraping")
REDES_MONITOR = {"facebook": "Facebook", "whatsapp": "WhatsApp"}  # TikTok tiene su propio botón
CADA_MONITOR = 20


def monitor(ruta, datos=None):
    cuerpo = None if datos is None else json.dumps(datos).encode("utf-8")
    peticion = urllib.request.Request(f"{MONITOR_URL}/api/{ruta}", data=cuerpo,
                                      headers={"Content-Type": "application/json", "X-Monitor": "1"})
    try:
        with urllib.request.urlopen(peticion, timeout=60) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        try:
            motivo = json.loads(error.read().decode("utf-8")).get("error")
        except ValueError:
            motivo = ""
        raise RuntimeError(motivo or f"el monitor respondió {error.code}") from None
    except (OSError, ValueError):
        raise RuntimeError("el monitor (:8095) no responde. No publiqué nada por otro lado.") from None


def campana_monitor():
    """La campaña de la marca que tiene Facebook o WhatsApp, con el estado de cada red."""
    for campana in monitor("publicidad")["campanas"]:
        redes = {red: dato for red, dato in campana["redes"].items() if red in REDES_MONITOR}
        if campana.get("marca") == MONITOR_MARCA and redes:
            return campana, redes
    raise RuntimeError(f"el monitor no tiene una campaña de {MONITOR_MARCA}")


def estado_red(red, dato):
    listo = dato["estado"] == "activa" and dato["cupo_ahora"]
    marca = "⏳" if dato["en_curso"] else "🟢" if listo else "⚪"
    return f"{marca} <b>{REDES_MONITOR[red]}</b>: {esc(dato['motivo'])}"


def publicar_por_monitor(chat, mensaje, simular, solo="", dios=False):
    """Lanza por el monitor la red `solo`; vacía = Facebook y WhatsApp."""
    try:
        campana, redes = campana_monitor()
        if solo:
            if solo not in redes:
                raise RuntimeError(f"la campaña no tiene {REDES_MONITOR[solo]}")
            redes = {solo: redes[solo]}
    except Exception as error:
        enviar(chat, f"⚠️ No pude publicar: {esc(error)}", MAIN_KB, html=True)
        return
    lanzadas, lineas = {}, []
    for red, dato in redes.items():
        puede = dato["prueba_disponible"] if simular else (dato["estado"] == "activa" and (dato["cupo_ahora"] or dios))
        if dato["en_curso"] or not puede:
            lineas.append(estado_red(red, dato))
            continue
        try:
            payload = {"campana": campana["id"], "red": red, "confirmar": not simular}
            if dios and not simular:
                payload["dios"] = True
            monitor("publicidad-simular" if simular else "publicidad-lanzar", payload)
        except Exception as error:
            lineas.append(f"⚠️ <b>{REDES_MONITOR[red]}</b>: {esc(error)}")
            continue
        lanzadas[red] = (dato.get("ultima") or {}).get("inicio")
        if simular:
            detalle = "simulando."
        elif dios:
            detalle = "publicando en modo dios (todos los grupos disponibles, con pausas cortas)."
        else:
            detalle = f"publicando en {dato['cupo_ahora']} grupo(s)."
        lineas.append(f"🚀 <b>{REDES_MONITOR[red]}</b>: {detalle}")
    log(f"publicidad por el monitor simular={simular} dios={dios} redes={list(lanzadas)}")
    titulo = "🖥 Simulación" if simular else "⚡ Modo dios" if dios else "🚀 Publicidad"
    cierre = "Te aviso cuando termine." if lanzadas else "No se lanzó nada."
    texto = f"<b>{titulo}</b>\n\n" + "\n".join(lineas) + f"\n\n{cierre}"
    if editar(chat, mensaje, texto, html=True) is None:
        enviar(chat, texto, html=True)
    if lanzadas:
        threading.Thread(target=vigilar_publicidad, args=(chat, lanzadas), daemon=True).start()


def vigilar_publicidad(chat, lanzadas):
    """Espera a que el monitor termine cada red y cuenta el resultado por Telegram."""
    quietas, sin_respuesta = {}, 0
    limite = time.time() + 4 * 3600
    while lanzadas and time.time() < limite:
        time.sleep(CADA_MONITOR)
        try:
            _, redes = campana_monitor()
            sin_respuesta = 0
        except Exception:
            sin_respuesta += 1
            if sin_respuesta == 15:
                enviar(chat, "⚠️ Dejé de ver el monitor mientras publicaba. Revisa el panel :8095.", MAIN_KB)
                return
            continue
        for red, antes in list(lanzadas.items()):
            dato = redes.get(red) or {}
            if dato.get("en_curso"):
                quietas.pop(red, None)
                continue
            ultima = dato.get("ultima") or {}
            if ultima.get("inicio") == antes:
                quietas[red] = quietas.get(red, 0) + 1
                if quietas[red] < 6:  # recién arranca: dale 2 minutos antes de darlo por caído
                    continue
                texto = f"⚠️ {REDES_MONITOR[red]}: se detuvo sin dejar resultado. Revisa el panel :8095."
            else:
                ok, fallos = ultima.get("ok") or 0, ultima.get("fallos") or 0
                texto = (f"{'✅' if ok and not fallos else '⚠️'} {REDES_MONITOR[red]} terminó: {ok} bien, "
                         f"{fallos} con falla. {ultima.get('motivo') or ''}").strip()
            del lanzadas[red]
            enviar(chat, texto, MAIN_KB)
    if lanzadas:
        enviar(chat, "⏱️ La publicidad sigue después de 4 h. Revisa el panel :8095.", MAIN_KB)


def cmd_lanzar(chat, args=""):
    pedida = args.strip().lower()[:1]  # «/lanzar whatsapp» o «/lanzar facebook», aunque venga mal escrito
    if solo := {"w": "whatsapp", "f": "facebook"}.get(pedida):
        confirmar_modo_dios(chat, None, solo)
        return
    try:
        _campana, redes = campana_monitor()
        estado = "\n".join(estado_red(red, dato) for red, dato in redes.items())
    except Exception as error:
        estado = f"⚠️ {esc(error)}"
    enviar(chat, f"<b>🚀 Publicidad de ChambaTex</b>\n\n{estado}\n\nCada grupo recibe el video de su tema.\n"
                 "🚀 Publica ahora, dentro del cupo que cuida el monitor.\n"
                 "⚡ Modo dios: publica ya en la red que elijas.",
           {"inline_keyboard": [
               [boton("🚀 WhatsApp", "lanz:cupo:whatsapp"), boton("🚀 Facebook", "lanz:cupo:facebook")],
               [boton("⚡ WhatsApp", "lanz:dios:whatsapp"), boton("⚡ Facebook", "lanz:dios:facebook")],
               [boton("⚡ Las dos redes", "lanz:dios:")],
               [boton("🎵 TikTok", "lanz:tk:")],
               [boton("🖥 Simular", "lanz:sim:"), boton("❌ Cancelar", "lanz:x")],
           ]}, html=True)


def confirmar_modo_dios(chat, mensaje, solo=""):
    donde = REDES_MONITOR.get(solo, "Facebook y WhatsApp")
    texto = (f"<b>⚡ Modo dios · {donde}</b>\n\n"
             f"Publica YA en {donde} en TODOS los grupos disponibles, uno por uno con pausas cortas. "
             "Ignora topes y descansos. Mantiene candado de perfil y sesión.")
    teclado = {"inline_keyboard": [
        [boton("⚡ Sí, publicar ya", f"lanz:diosok:{solo}")],
        [boton("🖥 Simular", f"lanz:sim:{solo}"), boton("❌ Cancelar", "lanz:x")],
    ]}
    if not mensaje or editar(chat, mensaje, texto, teclado, html=True) is None:
        enviar(chat, texto, teclado, html=True)


def cmd_progreso(chat, _=""):
    dato = manage_nube("actualizacion", "consultar")
    if not dato or dato == "NADA":
        enviar(chat, "⚪ No hay ninguna actualización en curso.", MAIN_KB)
        return
    pk, estado, progreso, etapa, nombre = dato.split("|", 4)
    if estado == Actualizacion.Estado.PEDIDA:
        enviar(chat, f"🟡 Carga #{pk} esperando a la PC.", MAIN_KB)
        return
    if estado == Actualizacion.Estado.CORRIENDO:
        enviar(chat, f"🔄 Carga #{pk}: <b>{progreso}%</b>\n{esc(etapa or 'Preparando la PC')}",
               {"inline_keyboard": [[boton("🔄 Actualizar estado", "a:progreso")]]}, html=True)
        return
    icono = "✅" if estado == Actualizacion.Estado.OK else "⚠️"
    enviar(chat, f"{icono} Carga #{pk}: {esc(nombre)}", MAIN_KB)


def cmd_actualizar(chat, _=""):
    pedido = manage_nube("actualizacion", "pedir")
    if not pedido or "|" not in pedido:
        enviar(chat, "⚠️ No pude pedir la carga a la nube. Revisa el registro del bot.", MAIN_KB)
        return
    pk, tipo = pedido.split("|", 1)
    if tipo == "existente":
        enviar(chat, f"Ya hay una carga #{pk} en camino.", MAIN_KB)
        return
    try:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", VIGILAR],
            cwd=PROJECT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW | DETACHED_PROCESS)
        cuando = "La PC la está arrancando ahora."
    except Exception as error:
        log(f"no pude disparar la carga #{pk}: {type(error).__name__}")
        cuando = "La PC la toma en unos 5 minutos."
    enviar(chat, f"✅ Pedí la carga #{pk}. {cuando}\n"
           "Te aviso el avance por aquí. Mira también con /progreso.\n"
           "Cada cuánto se carga sola: /frecuencia", MAIN_KB)


FRECUENCIAS = [(15, "15 min"), (30, "30 min"), (60, "1 hora"), (120, "2 horas"), (180, "3 horas"),
               (360, "6 horas"), (720, "12 horas"), (1440, "1 día"), (0, "⏸ Solo a mano")]


def texto_frecuencia(minutos):
    return {15: "15 minutos", 30: "30 minutos", 60: "1 hora", 120: "2 horas", 180: "3 horas", 360: "6 horas",
            720: "12 horas", 1440: "1 día"}.get(minutos, f"{minutos} minutos")


def cmd_frecuencia(chat, _="", mid=None, nuevo=None):
    """Cada cuánto sube la PC los leads nuevos a la web (Percy, 01-12-2026). Se guarda en la web
    (Configuración), así el admin muestra lo mismo."""
    argumentos = ["actualizacion", "frecuencia"] + (["--minutos", str(nuevo)] if nuevo is not None else [])
    crudo = manage_nube(*argumentos)
    partes = crudo.split("|") if crudo else []
    if len(partes) != 3 or not partes[0].isdigit():
        enviar(chat, "⚠️ No pude leer la frecuencia en la web. Prueba en un momento.", MAIN_KB)
        return
    minutos, ultima, proxima = int(partes[0]), partes[1], partes[2]
    if minutos:
        lineas = [f"<b>⏱️ Carga de leads: cada {texto_frecuencia(minutos)}</b>"]
    else:
        lineas = ["<b>⏱️ Carga de leads: en pausa</b>", "Solo se suben cuando tocas 🔄 Actualizar."]
    if ultima:
        lineas.append(f"Última carga: {esc(ultima[11:16])} del {esc(ultima[8:10])}/{esc(ultima[5:7])}")
    if minutos and proxima:
        lineas.append(f"Próxima: ~{esc(proxima[11:16])} (la PC revisa cada 5 min; una carga tarda ~10 min)")
    if nuevo is not None:
        lineas.insert(0, "✅ Guardado.")
    lineas.append("\nElige cada cuánto:")
    filas, fila = [], []
    for valor, etiqueta in FRECUENCIAS:
        fila.append(boton(("✅ " if valor == minutos else "") + etiqueta, f"frec:{valor}"))
        if len(fila) == 3:
            filas.append(fila)
            fila = []
    if fila:
        filas.append(fila)
    teclado = {"inline_keyboard": filas}
    texto = "\n".join(lineas)
    if mid:
        editar(chat, mid, texto, teclado, html=True)
    else:
        enviar(chat, texto, teclado, html=True)


def cmd_nuevo(chat, _=""):
    ESTADO.pop("session_id", None)
    ESTADO.pop("wizard", None)
    ESTADO.pop("verificar", None)
    ESTADO.pop("esperando", None)
    guardar_estado()
    enviar(chat, "🆕 Nueva conversación: tu próxima instrucción empieza desde cero.", MAIN_KB)


def cmd_detener(chat, _=""):
    enviar(chat, "🛑 Detenido." if AGENTE.detener() else "No había nada corriendo.", MAIN_KB)


def cmd_admin(chat, _=""):
    enviar(chat, f"<b>🔗 Paneles</b>\nLocal: {LOCAL_URL}/{ADMIN_RUTA}/actualizar-leads/\n"
           f"Web: {PROD_URL}/{ADMIN_RUTA}/actualizar-leads/", MAIN_KB, html=True)


def dato_verificacion(accion, celular, pk=None):
    argumentos = ["verificar_celular", accion, celular]
    if pk:
        argumentos += ["--id", str(pk)]
    crudo = manage_nube(*argumentos)
    try:
        dato = json.loads(crudo)
    except (TypeError, ValueError):
        log(f"verificar: respuesta no válida en {accion}")
        return None
    return dato if isinstance(dato, dict) else None


def cmd_verificar(chat, texto=""):
    celular = normalizar_celular(texto)
    if len(celular) != 9 or not celular.startswith("9"):
        ESTADO["esperando"] = "verificar"
        ESTADO["esperando_desde"] = time.time()
        ESTADO.pop("verificar", None)
        guardar_estado()
        enviar(chat, "<b>✅ Verificar celular</b>\n\n"
               "Escribe los 9 dígitos del celular de la cuenta (acepta +51).\n"
               "Escribe /cancelar para salir.", html=True)
        return
    dato = dato_verificacion("buscar", celular)
    if dato is None:
        enviar(chat, "⚠️ No pude consultar Supabase. Revisa el registro del bot.", MAIN_KB)
        return
    if not dato.get("encontrado"):
        enviar(chat, "No encontré una cuenta con ese celular en Supabase.", MAIN_KB)
        return
    ESTADO["verificar"] = {
        "id": dato.get("id"), "celular": celular,
        "nombre": dato.get("nombre", ""),
    }
    ESTADO.pop("esperando", None)
    guardar_estado()
    rol = dict(Usuario.Rol.choices).get(dato.get("rol"), "")
    if dato.get("equipo"):
        rol = (rol + " · equipo").strip()
    estado = "ya figura verificada" if dato.get("verificado") else "todavía no está verificada"
    texto = (f"<b>¿Confirmas esta verificación?</b>\n\n"
             f"<b>#{esc(dato.get('id'))} {esc(dato.get('nombre'))}</b> · {esc(rol)}\n"
             f"Celular: {esc(dato.get('celular') or '(oculto)')} · {estado}\n\n"
             "Confirma solo si la persona te escribió desde ese número.")
    teclado = {"inline_keyboard": [[boton("✅ Marcar verificado", "v:confirmar"),
                                    boton("❌ Cancelar", "v:cancelar")]]}
    enviar(chat, texto, teclado, html=True)


TEXTO_PEDIR_CLAVE = ("<b>🔑 Contraseña temporal</b>\n\n"
                     "Para quien no puede entrar a la web. Escribe los 9 dígitos del celular <b>con el que creó la "
                     "cuenta</b> (acepta +51).\nEscribe /cancelar para salir.")


def cmd_clave(chat, texto=""):
    """Percy 02-12-2026: contraseña temporal autogenerada (24 h); al entrar la web le pide crear la suya."""
    celular = normalizar_celular(texto)
    if len(celular) != 9 or not celular.startswith("9"):
        ESTADO["esperando"] = "clave"
        ESTADO["esperando_desde"] = time.time()
        ESTADO.pop("clave", None)
        guardar_estado()
        enviar(chat, TEXTO_PEDIR_CLAVE, html=True)
        return
    crudo = manage_nube("clave_temporal", "buscar", celular)
    try:
        dato = json.loads(crudo)
    except (TypeError, ValueError):
        enviar(chat, "⚠️ No pude consultar la web ahora. Prueba en un momento.", MAIN_KB)
        return
    if not dato.get("encontrado"):
        enviar(chat, "No hay ninguna cuenta con ese celular. Seguro la creó con otro número: pídele el otro y "
               "vuelve a tocar 🔑. Si nunca la creó, que toque «Crear mi cuenta gratis».", MAIN_KB)
        return
    # Percy 14-12-2026: permitir también equipo (confirmado por WhatsApp).
    ESTADO["clave"] = {"id": dato["id"], "celular": celular}
    ESTADO.pop("esperando", None)
    guardar_estado()
    rol = dict(Usuario.Rol.choices).get(dato.get("rol"), "")
    ingreso = f"Entró por última vez el {esc(dato['ultimo_ingreso'])}" if dato.get("ultimo_ingreso") else "Nunca entró"
    enviar(chat, f"<b>¿Le doy una contraseña temporal?</b>\n\n<b>#{esc(dato['id'])} {esc(dato.get('nombre'))}</b>"
           f" · {esc(rol)}\nCelular: {esc(dato.get('celular'))} · {ingreso}\n\n"
           "Su contraseña de ahora deja de servir. Hazlo solo si te escribió desde ese número.",
           {"inline_keyboard": [[boton("🔑 Generar", "k:generar"), boton("❌ Cancelar", "k:cancelar")]]}, html=True)


def manejar_clave(chat, mensaje, accion):
    if accion == "pedir":
        ESTADO["esperando"] = "clave"
        ESTADO["esperando_desde"] = time.time()
        ESTADO.pop("clave", None)
        guardar_estado()
        editar(chat, mensaje, TEXTO_PEDIR_CLAVE, html=True)
        return
    pendiente = ESTADO.pop("clave", None)
    guardar_estado()
    if accion != "generar" or not pendiente:
        editar(chat, mensaje, "Cancelado." if accion == "cancelar" else "Ya no hay nada pendiente.", MAIN_KB)
        return
    crudo = manage_nube("clave_temporal", "generar", pendiente["celular"], "--id", str(pendiente["id"]))
    try:
        dato = json.loads(crudo)
    except (TypeError, ValueError):
        editar(chat, mensaje, "⚠️ No pude generar la contraseña. Revisa /logs.", MAIN_KB)
        return
    log(f"clave temporal por Telegram: cuenta #{dato.get('id')} por chat {chat}")
    editar(chat, mensaje, f"✅ <b>Contraseña temporal:</b> <code>{esc(dato['temporal'])}</code>\n"
           f"Vence el {esc(dato['vence'])}. Reenvíale el mensaje de abajo 👇", html=True)
    enviar(chat, f"Hola 👋 Esta es tu contraseña temporal de ChambaTex: <code>{esc(dato['temporal'])}</code>\n\n"
           f"1. Entra a www.chambatex.pe/cuenta/entrar/\n"
           f"2. Pon tu celular {esc(dato['celular'])} (el mismo con el que creaste la cuenta) y esta contraseña.\n"
           "3. Te pedirá crear tu propia contraseña: anótala.\n\nSirve por 24 horas.", MAIN_KB, html=True)


def cmd_cancelar(chat, _=""):
    borrar_wizard(chat)
    ESTADO.pop("verificar", None)
    ESTADO.pop("clave", None)
    ESTADO.pop("esperando", None)
    ESTADO.pop("lw", None)
    guardar_estado()
    enviar(chat, "Cancelado.", MAIN_KB)


def manejar_verificacion(chat, mensaje, accion):
    if accion == "pedir":
        ESTADO["esperando"] = "verificar"
        ESTADO["esperando_desde"] = time.time()
        ESTADO.pop("verificar", None)
        guardar_estado()
        editar(chat, mensaje, "<b>✅ Verificar celular</b>\n\n"
               "Escribe los 9 dígitos del celular de la cuenta (acepta +51).\n"
               "Escribe /cancelar para salir.", html=True)
        return
    pendiente = ESTADO.get("verificar")
    if not pendiente:
        editar(chat, mensaje, "Ya no hay una verificación pendiente.", MAIN_KB)
        return
    if accion == "cancelar":
        ESTADO.pop("verificar", None)
        ESTADO.pop("esperando", None)
        guardar_estado()
        editar(chat, mensaje, "Cancelado.", MAIN_KB)
        return
    if accion not in ("confirmar", "deshacer"):
        return
    operacion = "desmarcar" if accion == "deshacer" else "marcar"
    dato = dato_verificacion(operacion, pendiente.get("celular", ""), pendiente.get("id"))
    if dato is None:
        editar(chat, mensaje, "⚠️ No pude escribir en Supabase. Revisa el registro del bot.", MAIN_KB)
        return
    log(f"verificación por Telegram: cuenta #{dato.get('id')} {operacion} por chat {chat}")
    if accion == "confirmar":
        verificar_avisar_wa(chat, pendiente.get("celular", ""), dato.get("nombre", ""))
    visible = dato.get("celular") or "9···" + str(pendiente.get("celular", ""))[-3:]
    if accion == "confirmar":
        texto = (f"✅ <b>Celular verificado</b>\n\n"
                 f"<b>#{esc(dato.get('id'))} {esc(dato.get('nombre'))}</b> · {esc(visible)}\n\n"
                 "Si te equivocaste, puedes deshacerlo.")
        teclado = {"inline_keyboard": [[boton("↩️ Deshacer", "v:deshacer"),
                                        boton("❌ Terminar", "v:cancelar")]]}
    else:
        texto = (f"↩️ <b>Verificación quitada</b>\n\n"
                 f"<b>#{esc(dato.get('id'))} {esc(dato.get('nombre'))}</b> · {esc(visible)}")
        teclado = {"inline_keyboard": [[boton("✅ Marcar de nuevo", "v:confirmar"),
                                        boton("❌ Terminar", "v:cancelar")]]}
    editar(chat, mensaje, texto, teclado, html=True)


def cmd_logs(chat, _=""):
    partes = []
    for nombre in ("vigilar.log", "sincronizar.log"):
        ruta = os.path.join(PROJECT, "datos", nombre)
        if os.path.isfile(ruta):
            with open(ruta, encoding="utf-8", errors="replace") as archivo:
                lineas = archivo.readlines()[-8:]
            limpias = [CELULAR.sub("(oculto)", x.strip()) for x in lineas if x.strip()]
            partes.append(f"<b>{nombre}</b>\n" + esc("\n".join(limpias)))
    enviar(chat, "\n\n".join(partes) or "No hay registros todavía.", MAIN_KB, html=True)


def cmd_buscar(chat, texto=""):
    if not texto.strip():
        ESTADO["esperando"] = "buscar"
        ESTADO["esperando_desde"] = time.time()
        guardar_estado()
        enviar(chat, "🔎 Escribe lo que buscas (nombre, prenda o zona).")
        return
    q = texto.strip()
    filas = Perfil.objects.filter(Q(nombre__icontains=q) | Q(descripcion__icontains=q) |
                                  Q(zona__nombre__icontains=q)).select_related("zona")[:5]
    if not filas:
        enviar(chat, f"No encontré fichas para «{q}».", MAIN_KB)
        return
    lineas = [f"• <b>{esc(p.nombre)}</b> · {esc(p.zona.nombre if p.zona else 'Lima')} · /ficha_{p.pk}"
              for p in filas]
    enviar(chat, "<b>Resultados</b>\n" + "\n".join(lineas), MAIN_KB, html=True)


def cmd_fichas(chat, _=""):
    tipos = Perfil.objects.values("tipo").annotate(total=Count("pk"))
    lineas = [f"• {d['tipo']}: {d['total']:,}" for d in tipos]
    enviar(chat, "<b>📁 Fichas</b>\n" + "\n".join(lineas), MAIN_KB, html=True)


def cmd_avisos(chat, _=""):
    estados = Aviso.objects.values("estado").annotate(total=Count("pk"))
    lineas = [f"• {d['estado']}: {d['total']:,}" for d in estados]
    enviar(chat, "<b>📣 Avisos</b>\n" + "\n".join(lineas), MAIN_KB, html=True)


def cmd_usuarios(chat, _=""):
    crudo = manage_nube("usuarios_recientes", "--limit", "10")
    origen = "Supabase"
    if not crudo:
        origen = "BD local (sin acceso a la nube)"
        filas_locales = [{
            "id": u.pk,
            "nombre": u.nombre,
            "rol": u.get_rol_display(),
            "celular": "9···" + u.celular[-3:],
            "verificado": u.celular_verificado,
            "equipo": u.is_staff,
            "creado": timezone.localtime(u.creado).strftime("%d/%m %H:%M"),
        } for u in Usuario.objects.order_by("-pk")[:10]]
        crudo = json.dumps({"total": Usuario.objects.count(), "usuarios": filas_locales}, ensure_ascii=False)
    try:
        dato = json.loads(crudo)
    except (TypeError, ValueError):
        log("usuarios: respuesta de la nube no válida")
        enviar(chat, "⚠️ No pude leer las cuentas ahora.", MAIN_KB)
        return
    lineas = []
    for u in dato.get("usuarios", []):
        marcas = []
        if u.get("verificado"):
            marcas.append("verificado")
        if u.get("equipo"):
            marcas.append("equipo")
        extra = f" · {' · '.join(marcas)}" if marcas else ""
        lineas.append(
            f"• <b>#{esc(u.get('id', ''))} {esc(u.get('nombre', ''))}</b> · "
            f"{esc(u.get('rol', ''))} · {esc(u.get('celular', ''))} · "
            f"{esc(u.get('creado', ''))}{extra}")
    enviar(chat, "<b>👥 Usuarios en ChambaTex</b>\n"
           f"{origen}: {dato.get('total', 0):,} en total\n\n" +
           ("\n".join(lineas) or "Sin cuentas todavía."), MAIN_KB, html=True)


def _activos(limite=10):
    """Filas activas: primero la nube; si falla, la BD local (misma máscara de celular)."""
    crudo = manage_nube("usuarios_activos", "--limit", str(limite))
    if crudo:
        try:
            filas = json.loads(crudo).get("usuarios", [])
            if filas:
                return filas, "Producción"
        except (TypeError, ValueError):
            log("activos: respuesta de la nube no válida")
    return filas_activas(limite), "BD local"


def cmd_activos(chat, _=""):
    filas, origen = _activos(10)
    lineas = []
    botones = []
    for u in filas:
        ident = esc(u.get("id", ""))
        ultimo = u.get("para_ti") or u.get("entrada") or "sin registro"
        celular = esc(u.get("celular", ""))
        lineas.append(
            f"• <b>#{ident} {esc(u.get('nombre', ''))}</b> · {esc(u.get('rol', ''))}\n"
            f"  {esc(u.get('vistas', 0))}x Para ti · último: {esc(ultimo)} · {celular}")
        if u.get("wa"):
            botones.append({"text": f"WhatsApp #{ident}", "url": u["wa"]})
    teclado = {"inline_keyboard": [botones[i:i + 2] for i in range(0, len(botones), 2)]}
    teclado["inline_keyboard"].append([boton("Actualizar", "a:activos")])
    enviar(chat, "<b>Más activos en ChambaTex</b>\n"
                 "Veces que abrieron Para ti (el conteo empieza hoy)\n\n" +
           ("\n".join(lineas) or "Sin actividad todavía.") + f"\n\nFuente: {origen}",
           teclado, html=True)


def cmd_ficha(chat, pk=""):
    if not pk.isdigit():
        enviar(chat, "Uso: /ficha_123")
        return
    perfil = Perfil.objects.filter(pk=int(pk)).select_related("zona").first()
    if perfil is None:
        enviar(chat, "No existe esa ficha.")
        return
    url = LOCAL_URL + perfil.get_absolute_url()
    enviar(chat, f"<b>{esc(perfil.nombre)}</b>\n{esc(perfil.descripcion[:500])}\n\n"
           f"Web: {esc(PROD_URL + perfil.get_absolute_url())}\nLocal: {esc(url)}", MAIN_KB, html=True)


def panel_tipos():
    nombres = dict(carga_manual.TIPOS)
    filas = [[boton(nombres[t], f"lead:tipo:{t}")] for t in nombres]
    filas.append([boton("❌ Cancelar", "x:cancel")])
    return "<b>➕ Cargar lead</b>\n¿Qué encontraste?", {"inline_keyboard": filas}


def panel_zonas():
    zonas = list(Zona.objects.filter(activo=True).values_list("pk", "nombre")[:12])
    filas = [[boton(nombre, f"lead:zona:{pk}") for pk, nombre in zonas[i:i + 2]]
             for i in range(0, len(zonas), 2)]
    filas.append([boton("✏️ Escribir zona", "lead:zona:otra"), boton("❌ Cancelar", "x:cancel")])
    return "<b>📍 Zona</b>", {"inline_keyboard": filas}


def cmd_lead(chat, _=""):
    cuentas_nicho = obtener_cuentas_por_nicho()
    if not cuentas_nicho:
        enviar(chat, f"No hay cuentas activas del nicho '{NICHO_GLOBAL}' en el registro.", MAIN_KB)
        return
    if len(cuentas_nicho) == 1:
        c = cuentas_nicho[0]
        ESTADO["cuenta_id"] = c["id"]
        ESTADO["cuenta_nombre"] = c.get("negocio", "")
        ESTADO["cuenta_rol"] = c.get("rol", "")
        ESTADO["cuenta_nicho"] = c.get("nicho_cuenta", "")
        ritmo = obtener_rhythmocuenta(c["id"])
        if ritmo:
            ESTADO["ritmo_default"] = ritmo.get("tope_diario", 0)
    else:
        ESTADO["cuentas_pendientes"] = [c["id"] for c in cuentas_nicho]
        filas = [[boton(f"{c.get('negocio', c['id'])} ({c['red']})", f"lead:cuenta:{c['id']}")]
                 for c in cuentas_nicho]
        filas.append([boton("❌ Cancelar", "x:cancel")])
        enviar(chat, f"<b>📋 Selecciona cuenta del nicho {NICHO_GLOBAL}</b>\nEscucha todas las cuentas de este nicho. Elige con cuál cargar este lead:",
               {"inline_keyboard": filas}, html=True)
        return
    ESTADO["wizard"] = {"paso": "tipo"}
    ESTADO.pop("esperando", None)
    guardar_estado()
    texto, teclado = panel_tipos()
    enviar(chat, texto, teclado, html=True)


def borrar_wizard(chat):
    ESTADO.pop("wizard", None)
    FOTOS.pop(chat, None)
    guardar_estado()


def confirmar_lead(chat, mensaje=None):
    w = ESTADO.get("wizard", {})
    zona = Zona.objects.filter(pk=w.get("zona_id")).first()
    wa = w.get("whatsapp") or "sin WhatsApp"
    foto = "con foto" if chat in FOTOS else "sin foto"
    texto = ("<b>¿Lo guardo?</b>\n\n"
             f"Tipo: {esc(w.get('tipo'))}\nZona: {esc(zona.nombre if zona else '?')}\n"
             f"WhatsApp: {esc(wa)}\n{foto}\n\n"
             f"Texto: {esc(w.get('texto', '')[:600])}\n\n"
             "Si hay foto, confirmas que no se ven celulares, nombres ni caras.")
    teclado = {"inline_keyboard": [[boton("✅ Guardar", "lead:guardar"),
                                    boton("❌ Cancelar", "x:cancel")]]}
    if mensaje:
        editar(chat, mensaje, texto, teclado, html=True)
    else:
        enviar(chat, texto, teclado, html=True)


def descargar_foto(file_id):
    archivo = tg("getFile", {"file_id": file_id}, timeout=20)
    if not archivo or not archivo.get("file_path"):
        return None
    with abrir_telegram(urllib.request.Request(ARCHIVO + archivo["file_path"]), timeout=60) as respuesta:
        return respuesta.read()


def wizard_mensaje(chat, mensaje):
    w = ESTADO.get("wizard")
    if not w:
        return False
    paso = w.get("paso")
    texto = (mensaje.get("text") or mensaje.get("caption") or "").strip()
    if texto == "/cancelar":
        borrar_wizard(chat)
        enviar(chat, "Cancelado.", MAIN_KB)
        return True
    if paso == "tipo":
        cuenta_id = ESTADO.get("cuenta_id", MONITOR_ACCOUNT)
        if cuenta_id:
            config_cuenta = obtener_config_cuenta(cuenta_id)
            if config_cuenta:
                nicho = config_cuenta.get("nicho_cuenta", "")
                tipos_default = {"textil": "personal", "oficios": "personal", "maquinas": "personal",
                                "textiles": "personal", "confeccion": "personal"}
                tipo_sugerido = tipos_default.get(nicho, "personal")
                w["tipo"] = w.get("tipo", tipo_sugerido)
        if "tipos" not in w:
            nombres = dict(carga_manual.TIPOS)
            filas = [[boton(nombres[t], f"lead:tipo:{t}")] for t in nombres]
            filas.append([boton("❌ Cancelar", "x:cancel")])
            texto  = "<b>➕ Cargar lead</b>\n¿Qué encontraste?"
            enviar(chat, texto, {"inline_keyboard": filas}, html=True)
            return True
    if paso in ("zona", "zona_texto"):
        zona = Zona.objects.filter(nombre__icontains=texto, activo=True).first()
        if zona is None:
            enviar(chat, "No encontré esa zona. Escribe otra o /cancelar.")
            return True
        w["zona_id"] = zona.pk
        w["paso"] = "texto"
        guardar_estado()
        enviar(chat, "📝 Pega el texto del anuncio o manda la foto con texto (opcional).")
        return True
    if paso == "texto":
        foto = None
        if mensaje.get("photo"):
            foto = descargar_foto(mensaje["photo"][-1]["file_id"])
            if foto:
                FOTOS[chat] = foto
        if not texto and not foto:
            enviar(chat, "Necesito texto o foto. Usa /cancelar para salir.")
            return True
        w["texto"] = texto or "Mira la foto del anuncio."
        w["paso"] = "whatsapp"
        guardar_estado()
        enviar(chat, "📲 WhatsApp de 9 dígitos (opcional). Escribe /saltar si no tiene.")
        return True
    if paso == "whatsapp":
        if texto and texto != "/saltar":
            digitos = re.sub(r"\D", "", texto)[-9:]
            if len(digitos) != 9 or not digitos.startswith("9"):
                enviar(chat, "El WhatsApp debe tener 9 dígitos y empezar con 9. Usa /saltar.")
                return True
            w["whatsapp"] = digitos
        else:
            w["whatsapp"] = ""
        w["paso"] = "confirmar"
        guardar_estado()
        confirmar_lead(chat)
        return True
    if paso == "confirmar":
        enviar(chat, "Usa ✅ Guardar o ❌ Cancelar.")
        return True
    return False


def guardar_lead(chat, mensaje):
    w = ESTADO.get("wizard", {})
    zona = Zona.objects.filter(pk=w.get("zona_id")).first()
    foto = FOTOS.get(chat)
    cuenta_nicho = w.get("cuenta_nicho") or ESTADO.get("cuenta_nicho", "")
    try:
        perfil, aviso, nuevo = carga_manual.cargar(
            tipo=w.get("tipo", "taller"), texto=w.get("texto", ""), zona=zona,
            whatsapp=w.get("whatsapp", ""), foto=io.BytesIO(foto) if foto else None)
    except Exception as error:
        editar(chat, mensaje, f"⚠️ No se pudo guardar: {esc(error)}", html=True)
        return
    borrar_wizard(chat)
    enlace = aviso.get_absolute_url() if aviso else perfil.get_absolute_url()
    log(f"lead guardado cuenta_nicho={cuenta_nicho} perfil={perfil.pk} nuevo={nuevo}")
    editar(chat, mensaje, f"✅ Guardado: {aviso.titulo if aviso else perfil.nombre}")
    enviar(chat, f"Abre la ficha: {esc(PROD_URL + enlace)}", MAIN_KB, html=True)


def ruta_buzon_central():
    """Ruta del buzon central del monitor-scraping."""
    return os.path.join(PROJECT, "..", "monitor-scraping", "datos", "avisos_genericos.jsonl")


def leer_leads_buzon(nicho=NICHO_GLOBAL, limite=20):
    """Leer leads del buzon central filtrados por nicho, sin duplicados."""
    ruta = ruta_buzon_central()
    if not os.path.isfile(ruta):
        return []
    try:
        sys.path.insert(0, os.path.join(PROJECT, "..", "monitor-scraping"))
        from buzon import Almacen
        from pathlib import Path
        almacen = Almacen(Path(ruta), Path(ruta + ".csv"))
        todos = reversed(list(almacen.todos()))  # los más nuevos primero
    except Exception as error:
        log(f"no se pudo leer buzon central: {error}")
        return []
    resultado = []
    vistos = set()
    for a in todos:
        if (a.nicho or "") != nicho:
            continue
        if a.id in vistos:
            continue
        vistos.add(a.id)
        resultado.append({
            "id": a.id,
            "red": a.red,
            "cuenta_id": a.cuenta_id,
            "negocio": a.negocio,
            "nicho": a.nicho,
            "tipo": a.tipo,
            "nombre": a.nombre or a.autor or "(sin nombre)",
            "texto": (a.texto or "")[:200],
            "contacto": a.contacto or "",
            "zona": a.distrito or "",
            "fecha": a.capturado[:16] if a.capturado else "",
            "fuente": a.fuente or "",
        })
        if len(resultado) >= limite:
            break
    return resultado


def cmd_leads_buzon(chat, _=""):
    """Mostrar leads del buzon central del nicho textil para revisar y guardar."""
    leads = leer_leads_buzon()
    if not leads:
        enviar(chat, f"No hay leads nuevos del buzon central para el nicho '{NICHO_GLOBAL}'.", MAIN_KB)
        return
    lineas = [f"<b>📥 Leads del buzon central · nicho {NICHO_GLOBAL}</b>\n"]
    for i, l in enumerate(leads[:10]):
        lineas.append(
            f"{i+1}. <b>{esc(l['nombre'])}</b> · {esc(l['red'])} · {esc(l['fecha'])}\n"
            f"   {esc(l['texto'][:80])}\n   Zona: {esc(l['zona'] or '-')}")
    lineas.append("\nSe cargan solos a la web, sin repetidos.")
    enviar(chat, "\n".join(lineas), {"inline_keyboard": [
        [boton("🔄 Cargarlos ahora", "a:actualizar")],
        [boton("🔄 Refrescar", "buzon:refrescar"), boton("❌ Cerrar", "x:cancel")]]}, html=True)


def manejar_texto(chat, mensaje):
    texto = (mensaje.get("text") or "").strip()
    if texto in ("/cancelar", "/cancel"):
        cmd_cancelar(chat)
        return
    esperando = ESTADO.get("esperando")
    if esperando:
        # La espera es de UN solo mensaje y caduca: antes quedaba pegada (también tras
        # reiniciar) y cualquier texto o botón volvía a pedir «Verificar celular».
        vencida = time.time() - ESTADO.get("esperando_desde", 0) > ESPERA_MAX
        es_orden = texto.startswith("/") or texto in BOTONES_TEXTO
        if vencida or es_orden or not texto:
            ESTADO.pop("esperando", None)
            ESTADO.pop("esperando_desde", None)
            guardar_estado()
            esperando = None
    if esperando in ("lw_numero", "lw_zona", "lw_marca"):
        ESTADO.pop("esperando", None)
        ESTADO.pop("esperando_desde", None)
        lw_texto(chat, texto, esperando)
        return
    if esperando == "verificar":
        ESTADO.pop("esperando", None)
        ESTADO.pop("esperando_desde", None)
        guardar_estado()
        celular = normalizar_celular(texto)
        if len(celular) == 9 and celular.startswith("9"):
            cmd_verificar(chat, texto)
        else:
            enviar(chat, "Eso no es un celular de 9 dígitos, así que salí de «Verificar celular». "
                   "Si querías verificar, toca ✅ Verificar otra vez.", MAIN_KB)
        return
    if esperando == "clave":
        ESTADO.pop("esperando", None)
        ESTADO.pop("esperando_desde", None)
        guardar_estado()
        celular = normalizar_celular(texto)
        if len(celular) == 9 and celular.startswith("9"):
            cmd_clave(chat, texto)
        else:
            enviar(chat, "Eso no es un celular de 9 dígitos, así que salí de «Contraseña temporal».", MAIN_KB)
        return
    if esperando == "buscar":
        ESTADO.pop("esperando", None)
        guardar_estado()
        cmd_buscar(chat, texto)
        return
    if ESTADO.get("wizard") and (texto in BOTONES_TEXTO or (texto.startswith("/") and texto != "/saltar")):
        borrar_wizard(chat)  # tocó otro botón del menú: no es el texto del anuncio
    if wizard_mensaje(chat, mensaje):
        return
    if texto in BOTONES_TEXTO:
        BOTONES_TEXTO[texto](chat, "")
        return
    if texto.startswith("/"):
        comando, _, argumento = texto.partition(" ")
        comando = comando.split("@")[0].lower()
        if comando.startswith("/ficha_"):
            cmd_ficha(chat, comando[len("/ficha_"):])
        else:
            COMANDOS_TEXTO.get(comando, lambda c, a: AGENTE.pedir(c, texto))(chat, argumento)
        return
    AGENTE.pedir(chat, texto)


def manejar_callback(cq):
    datos = cq.get("data", "")
    mensaje = cq.get("message") or {}
    chat = mensaje.get("chat", {}).get("id")
    mid = mensaje.get("message_id")
    responder(cq["id"])
    if chat != OWNER_ID:
        return
    if datos.startswith("lanz:"):
        partes = datos.split(":")
        accion = partes[1] if len(partes) > 1 else ""
        solo = partes[2] if len(partes) > 2 and partes[2] in REDES_MONITOR else ""
        if accion == "x":
            editar(chat, mid, "Cancelado.", MAIN_KB)
            return
        if accion in ("dios", "real"):  # «real» viene de mensajes viejos: también pide confirmar
            confirmar_modo_dios(chat, mid, solo)
            return
        if accion == "tk":
            menu_tiktok(chat, mid, partes[2] if len(partes) > 2 else "")
            return
        if accion in ("tkok", "tksim"):
            lanzar_tiktok(chat, mid, partes[2] if len(partes) > 2 else "", prueba=(accion == "tksim"))
            return
        if accion in ("diosok", "diossim", "sim", "cupo"):
            publicar_por_monitor(chat, mid, simular=accion not in ("diosok", "cupo"), solo=solo, dios=accion == "diosok")
        return
    if datos.startswith("lw:"):
        lw_callback(chat, mid, datos[3:])
        return
    if datos.startswith("v:"):
        manejar_verificacion(chat, mid, datos[2:])
        return
    if datos.startswith("vw:reintentar:"):
        editar(chat, mid, "Reintentando el aviso por WhatsApp...", MAIN_KB)
        verificar_avisar_wa(chat, datos.split(":", 2)[2])
        return
    if datos.startswith("va:"):
        partes = datos.split(":", 2)
        manejar_propuesta_verificacion(chat, mid, partes[1] if len(partes) > 1 else "",
                                       partes[2] if len(partes) > 2 else "")
        return
    if datos.startswith("k:"):
        manejar_clave(chat, mid, datos[2:])
        return
    if datos.startswith("frec:"):
        valor = datos.split(":", 1)[1]
        if valor.isdigit() and int(valor) in dict(FRECUENCIAS):
            cmd_frecuencia(chat, mid=mid, nuevo=int(valor))
        return
    if datos.startswith("pico:"):
        cmd_pico(chat, mid=mid, vista=datos.split(":", 1)[1] or "hoy")
        return
    if datos == "x:cancel":
        borrar_wizard(chat)
        editar(chat, mid, "Cancelado.", MAIN_KB)
        return
    if datos.startswith("lead:cuenta:"):
        cuenta_id = datos.split(":", 2)[2]
        config_cuenta = obtener_config_cuenta(cuenta_id)
        if not config_cuenta:
            editar(chat, mid, "⚠️ Cuenta no encontrada.", MAIN_KB)
            return
        ESTADO["cuenta_id"] = cuenta_id
        ESTADO["cuenta_nombre"] = config_cuenta.get("negocio", "")
        ESTADO["cuenta_rol"] = config_cuenta.get("rol", "")
        ESTADO["cuenta_nicho"] = config_cuenta.get("nicho_cuenta", "")
        ESTADO.pop("cuentas_pendientes", None)
        ritmo = obtener_rhythmocuenta(cuenta_id)
        if ritmo:
            ESTADO["ritmo_default"] = ritmo.get("tope_diario", 0)
        ESTADO["wizard"] = {"paso": "tipo"}
        guardar_estado()
        texto, teclado = panel_tipos()
        editar(chat, mid, texto, teclado, html=True)
        return
    if datos.startswith("lead:tipo:"):
        ESTADO["wizard"] = {"paso": "zona", "tipo": datos.split(":", 2)[2]}
        guardar_estado()
        texto, teclado = panel_zonas()
        editar(chat, mid, texto, teclado, html=True)
        return
    if (datos.startswith("lead:zona:") or datos == "lead:guardar") and not ESTADO.get("wizard"):
        editar(chat, mid, "Ese lead ya no está pendiente. Toca «➕ Cargar lead».")
        return
    if datos.startswith("lead:zona:"):
        w = ESTADO.get("wizard", {})
        valor = datos.split(":", 2)[2]
        if valor == "otra":
            w["paso"] = "zona_texto"
            guardar_estado()
            editar(chat, mid, "✏️ Escribe el nombre de la zona.")
            return
        w["zona_id"] = int(valor)
        w["paso"] = "texto"
        guardar_estado()
        editar(chat, mid, "📝 Pega el texto del anuncio o manda la foto.")
        return
    if datos == "lead:guardar":
        guardar_lead(chat, mid)
        return
    if datos == "buzon:refrescar":
        cmd_leads_buzon(chat, "")
        return
    if datos == "a:stop":
        cmd_detener(chat)
        return
    if datos == "a:nuevo":
        cmd_nuevo(chat)
        return
    if datos in ("a:mas", "a:folder"):
        texto, teclado = panel_mas() if datos == "a:mas" else panel_agente()
        editar(chat, mid, texto, teclado, html=True)
        return
    ACCIONES.get(datos, cmd_menu)(chat, "")


# ---------------------------------------------------------------- Enviar leads por WhatsApp (Percy 08-12-2026)
ENVIAR_WA = os.path.join(MONITOR_DIR, "enviar_whatsapp.py")
MONITOR_PY = CFG.get("MONITOR_PY") or os.path.join(sys.base_prefix, "pythonw.exe")  # el mismo Python del monitor
ENVIOS_WA = os.path.join(BASE, "envios_wa")


def verificar_avisar_wa(chat, celular, nombre=""):
    """Aviso automático por WhatsApp al confirmar una verificación desde Telegram (Percy 28-12-2026).

    Usa el mismo envío del monitor que los leads (enviar_whatsapp.py), con la cuenta
    de la marca configurada y respetando el turno/candado de la sesión.
    """
    tel = envio_leads.normalizar_numero(celular)
    if not VERIFICAR_WA_ACTIVO or not tel:
        return
    hoy = f"{timezone.localdate():%Y-%m-%d}"
    dia = ESTADO.get("vw_hoy") or {}
    if dia.get("fecha") == hoy and dia.get("n", 0) >= VERIFICAR_WA_TOPE_DIA:
        log(f"verificación WA: tope diario {VERIFICAR_WA_TOPE_DIA}, sin aviso a {tel[-3:]}")
        return
    if ESTADO.get("vw_enviando") and time.time() - ESTADO["vw_enviando"] < 900:
        log("verificación WA: ya hay un aviso en curso, sin duplicar")
        return
    os.makedirs(ENVIOS_WA, exist_ok=True)
    ruta = os.path.join(ENVIOS_WA, f"verificar_{timezone.localtime():%Y%m%d_%H%M%S}_{tel}.json")
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump({"marca": VERIFICAR_WA_MARCA, "tel": tel, "texto": VERIFICAR_WA_TEXTO},
                  archivo, ensure_ascii=False)
    try:
        proceso = subprocess.Popen(
            [MONITOR_PY, ENVIAR_WA, ruta], cwd=MONITOR_DIR, creationflags=NO_WINDOW,
            env={k: v for k, v in os.environ.items() if k != "__PYVENV_LAUNCHER__"},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        log(f"verificación WA: no pude abrir: {error}")
        return
    ESTADO["vw_enviando"] = time.time()
    guardar_estado()
    log(f"verificación WA: aviso en camino a {tel[:3]}···{tel[-3:]} ({nombre})")
    threading.Thread(target=verificar_vigilar, args=(chat, proceso, ruta, tel), daemon=True).start()


def verificar_vigilar(chat, proceso, ruta, tel):
    try:
        proceso.wait(timeout=900)
    except subprocess.TimeoutExpired:
        proceso.kill()
    ESTADO.pop("vw_enviando", None)
    try:
        with open(ruta, encoding="utf-8") as archivo:
            r = json.load(archivo)
    except (OSError, ValueError):
        r = {}
    if r.get("resultado") == "enviado":
        hoy = f"{timezone.localdate():%Y-%m-%d}"
        dia = ESTADO.get("vw_hoy") or {}
        ESTADO["vw_hoy"] = {"fecha": hoy, "n": (dia.get("n", 0) if dia.get("fecha") == hoy else 0) + 1}
        texto = f"📲 Aviso de verificación enviado por WhatsApp a {envio_leads.bonito(tel)}."
        teclado = None
    else:
        texto = (f"No se pudo avisar por WhatsApp a {envio_leads.bonito(tel)}: "
                 f"{r.get('detalle') or 'el proceso se cortó'}. La cuenta sí quedó verificada.")
        teclado = {"inline_keyboard": [[boton("Reintentar aviso", f"vw:reintentar:{tel}")]]}
    guardar_estado()
    log(f"verificación WA {tel[-3:]}: {r.get('resultado', 'sin resultado')}")
    enviar(chat, texto, teclado)


def revisar_propuestas_verificar():
    """Pedidos de verificación detectados en WhatsApp: ofrece a Percy verificar y avisar en 1 toque."""
    if not os.path.isfile(PROPUESTAS_VERIFICAR):
        return
    vistos = ESTADO.setdefault("va_vistos", [])
    pendientes = ESTADO.setdefault("va_pendientes", {})
    try:
        with open(PROPUESTAS_VERIFICAR, encoding="utf-8") as archivo:
            lineas = archivo.read().splitlines()
    except OSError as error:
        log(f"propuestas verificación: no pude leer: {error}")
        return
    hoy = f"{timezone.localdate():%Y-%m-%d}"
    dia = ESTADO.get("va_hoy") or {}
    usadas = dia.get("n", 0) if dia.get("fecha") == hoy else 0
    cambio = False
    for linea in lineas[-200:]:
        if not linea.strip() or linea in vistos or usadas >= 30:
            continue
        try:
            prop = json.loads(linea)
        except ValueError:
            vistos.append(linea)
            cambio = True
            continue
        tel = envio_leads.normalizar_numero(prop.get("tel", ""))
        if len(tel) != 9 or not tel.startswith("9"):
            vistos.append(linea)
            cambio = True
            continue
        dato = dato_verificacion("buscar", tel)
        if dato is None:
            log("propuestas verificación: Supabase no respondió; reintento en la próxima vuelta")
            break
        vistos.append(linea)
        cambio = True
        if not dato.get("encontrado"):
            log(f"propuestas verificación: sin cuenta para 9···{tel[-3:]}")
            enviar(OWNER_ID, f"📲 Pidieron verificar {envio_leads.bonito(tel)} pero no encontré cuenta con ese celular.")
            usadas += 1
            continue
        if dato.get("verificado"):
            log(f"propuestas verificación: cuenta #{dato.get('id')} ya figuraba verificada")
            continue
        token = "v" + (re.sub(r"\W", "", str(prop.get("id") or "")) or tel)[:10]
        pendientes[token] = {"id": dato.get("id"), "tel": tel, "nombre": dato.get("nombre", "")}
        rol = dict(Usuario.Rol.choices).get(dato.get("rol"), "")
        enviar(
            OWNER_ID,
            "<b>📲 Pedido de verificación</b>\n\n"
            f"<b>#{esc(dato.get('id'))} {esc(dato.get('nombre'))}</b> · {esc(rol)}\n"
            f"Celular: 9···{esc(tel[-3:])}\n"
            "Escribió desde ese número pidiendo confirmar su celular.\n\n"
            "¿Lo marco como verificado y le aviso por WhatsApp?",
            {"inline_keyboard": [[boton("✅ Verificar y avisar", f"va:ok:{token}"),
                                  boton("❌ Ignorar", f"va:no:{token}")]]},
            html=True,
        )
        usadas += 1
        log(f"propuestas verificación: ofrecida cuenta #{dato.get('id')} 9···{tel[-3:]}")
    if cambio:
        if len(vistos) > 1000:
            ESTADO["va_vistos"] = vistos[-1000:]
        ESTADO["va_hoy"] = {"fecha": hoy, "n": usadas}
        guardar_estado()


def manejar_propuesta_verificacion(chat, mid, accion, token):
    pendientes = ESTADO.setdefault("va_pendientes", {})
    prop = pendientes.pop(token, None)
    if prop is None:
        editar(chat, mid, "Esta propuesta ya fue atendida.", MAIN_KB)
        return
    guardar_estado()
    if accion != "ok":
        editar(chat, mid, "Ignorado.", MAIN_KB)
        return
    tel, nombre, pk = prop["tel"], prop.get("nombre", ""), prop.get("id")
    editar(chat, mid, "Marcando verificación y avisando por WhatsApp...", MAIN_KB)
    dato = dato_verificacion("marcar", tel, pk)
    if dato is None or not dato.get("verificado"):
        editar(chat, mid, "⚠️ No pude marcar la verificación en Supabase. Intenta de nuevo con /verificar.", MAIN_KB)
        return
    visible = dato.get("celular") or "9···" + tel[-3:]
    editar(chat, mid, f"✅ <b>Celular verificado</b>\n\n"
                      f"<b>#{esc(dato.get('id'))} {esc(dato.get('nombre'))}</b> · {esc(visible)}\n\n"
                      "Aviso por WhatsApp en camino.", MAIN_KB, html=True)
    verificar_avisar_wa(chat, tel, nombre)


LW_ZONAS_VISIBLES = 10
LW_PRENDAS_VISIBLES = 10
LW_ESP_VISIBLES = 10
LW_MAQ_VISIBLES = 10


def lw_catalogos():
    from directorio.models import Prenda, Zona, Especialidad, TipoMaquina
    prendas = {p.slug: p.nombre for p in Prenda.objects.filter(activo=True).exclude(slug__contains="qa")}
    zonas = {z.slug: z.nombre for z in Zona.objects.filter(activo=True).exclude(slug__contains="qa")}
    especialidades = {e.slug: e.nombre for e in Especialidad.objects.filter(activo=True)}
    tipos_maquina = {m.slug: m.nombre for m in TipoMaquina.objects.filter(activo=True)}
    return prendas, zonas, especialidades, tipos_maquina


def lw_hoy():
    hoy = f"{timezone.localdate():%Y-%m-%d}"
    dia = ESTADO.get("lw_hoy") or {}
    return dia.get("n", 0) if dia.get("fecha") == hoy else 0


def lw_buscar(w):
    """Leads de PRODUCCION (chambatex.pe), sin los ya enviados a ese numero."""
    ya = (ESTADO.get("lw_enviados") or {}).get(w["tel"], [])
    args = ["leads_whatsapp", "--tipo", w["tipo"], "--prenda", w.get("prenda", ""), "--zona", w.get("zona", ""),
            "--cantidad", str(w.get("cantidad", 10)), "--excluir", ",".join(ya[-1500:]),
            "--especialidad", w.get("especialidad", ""), "--tipo_maquina", w.get("tipo_maquina", ""),
            "--marca", w.get("marca", "")]
    if NUBE.get("PROD_REF"):
        linea = manage_nube(*args)
        try:
            return json.loads(linea) if linea else None
        except ValueError:
            log(f"leads_whatsapp: respuesta rara {linea[:120]}")
            return None
    from avisos.management.commands.leads_whatsapp import buscar
    return buscar(w["tipo"], w.get("prenda", ""), w.get("zona", ""), w.get("cantidad", 10), ya,
                  w.get("especialidad", ""), w.get("tipo_maquina", ""), w.get("marca", ""))


def lw_teclado(filas, atras=True):
    pie = ([boton("⬅️ Atrás", "lw:atras")] if atras else []) + [boton("❌ Cancelar", "lw:x")]
    return {"inline_keyboard": filas + [pie]}


def lw_panel(chat, mid=None):
    """Dibuja el paso que falta del envio (un solo mensaje que se va editando)."""
    w = ESTADO.get("lw") or {}
    prendas, zonas, especialidades, tipos_maquina = lw_catalogos()
    cabeza = "<b>Enviar leads por WhatsApp</b>\n"
    migas = envio_leads.resumen(w, prendas, zonas, especialidades, tipos_maquina)
    if migas:
        cabeza += f"{esc(migas)}\n"
    teclado = None
    tipo = w.get("tipo")
    pasos = envio_leads.pasos_de(tipo or "clientes")
    # hallar siguiente paso faltante
    faltan = [p for p in pasos if p not in w or (p == "cantidad" and not w.get("cantidad"))]
    # campos especiales: prenda/especialidad/tipo_maquina/marca/zona pueden ser "" (todos) => cuentan como presentes
    for campo in ("prenda", "especialidad", "tipo_maquina", "marca", "zona"):
        if campo in w and campo in faltan:
            faltan.remove(campo)
    paso = faltan[0] if faltan else None
    total = len(pasos)
    n = (pasos.index(paso) + 1) if paso in pasos else total

    if paso == "tel":
        recientes = (ESTADO.get("lw_numeros") or [])[:3]
        texto = cabeza + f"\n<b>{n}/{total} - A que numero?</b>\nEscribe el WhatsApp (ej.: 982 878 896)" + (" o elige uno reciente." if recientes else ".")
        ESTADO["esperando"], ESTADO["esperando_desde"] = "lw_numero", time.time()
        teclado = lw_teclado([[boton(f"{envio_leads.bonito(t)}", f"lw:tel:{t}")] for t in recientes], atras=False)
    elif paso == "tipo":
        texto = cabeza + f"\n<b>{n}/{total} - Que le mando?</b>"
        teclado = lw_teclado([[boton(b, f"lw:tipo:{k}")] for k, b, _ in envio_leads.TIPOS])
    elif paso == "prenda":
        texto = cabeza + f"\n<b>{n}/{total} - De que prenda?</b>"
        lista = list(prendas.items())[:LW_PRENDAS_VISIBLES]
        filas = [[boton(nm, f"lw:prenda:{s}") for s, nm in lista[i:i + 2]] for i in range(0, len(lista), 2)]
        teclado = lw_teclado([[boton("Todas las prendas", "lw:prenda:*")]] + filas)
    elif paso == "especialidad":
        label = "tipo de maquinista" if tipo == "maquinistas" else "puesto que busca"
        texto = cabeza + f"\n<b>{n}/{total} - Que {label}?</b>"
        lista = list(especialidades.items())[:LW_ESP_VISIBLES]
        filas = [[boton(nm, f"lw:esp:{s}") for s, nm in lista[i:i + 2]] for i in range(0, len(lista), 2)]
        teclado = lw_teclado([[boton("Cualquier oficio", "lw:esp:*")]] + filas)
    elif paso == "tipo_maquina":
        texto = cabeza + f"\n<b>{n}/{total} - Que tipo de maquina?</b>"
        lista = list(tipos_maquina.items())[:LW_MAQ_VISIBLES]
        filas = [[boton(nm, f"lw:maq:{s}") for s, nm in lista[i:i + 2]] for i in range(0, len(lista), 2)]
        teclado = lw_teclado([[boton("Cualquier maquina", "lw:maq:*")]] + filas)
    elif paso == "marca":
        texto = cabeza + f"\n<b>{n}/{total} - Que marca?</b>\nEscribe la marca (ej.: Juki, Brother) o elige cualquiera."
        ESTADO["esperando"], ESTADO["esperando_desde"] = "lw_marca", time.time()
        teclado = lw_teclado([[boton("Cualquier marca", "lw:marca:*")]])
    elif paso == "zona":
        texto = cabeza + f"\n<b>{n}/{total} - De que zona?</b>\nO escribe el nombre de otra zona."
        ESTADO["esperando"], ESTADO["esperando_desde"] = "lw_zona", time.time()
        lista = list(zonas.items())[:LW_ZONAS_VISIBLES]
        filas = [[boton(nm, f"lw:zona:{s}") for s, nm in lista[i:i + 2]] for i in range(0, len(lista), 2)]
        teclado = lw_teclado([[boton("Todo Lima", "lw:zona:*")]] + filas)
    elif paso == "cantidad":
        texto = cabeza + f"\n<b>{n}/{total} - Cuantos leads?</b>"
        teclado = lw_teclado([[boton(str(c), f"lw:cant:{c}") for c in envio_leads.CANTIDADES]])
    else:
        lw_vista_previa(chat, mid)
        return
    guardar_estado()
    if mid:
        editar(chat, mid, texto, teclado, html=True)
    else:
        enviar(chat, texto, teclado, html=True)


def lw_vista_previa(chat, mid=None):
    w = ESTADO.get("lw") or {}
    ESTADO.pop("esperando", None)
    prendas, zonas, especialidades, tipos_maquina = lw_catalogos()
    cabeza = f"<b>Enviar leads por WhatsApp</b>\n{esc(envio_leads.resumen(w, prendas, zonas, especialidades, tipos_maquina))}\n\n"
    if mid:
        editar(chat, mid, cabeza + "Buscando en ChambaTex...", html=True)
    else:
        mid = (tg("sendMessage", {"chat_id": chat, "text": cabeza + "Buscando en ChambaTex...",
                                  "parse_mode": "HTML"}, timeout=20) or {}).get("message_id")
    datos = lw_buscar(w)
    if datos is None:
        editar(chat, mid, cabeza + "No pude leer los leads de la web. Prueba otra vez en un rato.",
               lw_teclado([[boton("Reintentar", "lw:ver")]]), html=True)
        return
    items = datos.get("items") or []
    if not items:
        motivo = ("Ya le mandaste todos los de este filtro." if datos.get("total")
                  else "No hay leads con este filtro.")
        filas = []
        if w.get("zona"):
            filas.append([boton("Quitar zona (todo Lima)", "lw:zona:*")])
        if w.get("prenda"):
            filas.append([boton("Quitar prenda", "lw:prenda:*")])
        if w.get("especialidad"):
            filas.append([boton("Quitar oficio", "lw:esp:*")])
        if w.get("tipo_maquina"):
            filas.append([boton("Quitar tipo de maquina", "lw:maq:*")])
        if w.get("marca"):
            filas.append([boton("Quitar marca", "lw:marca:*")])
        editar(chat, mid, cabeza + f"{motivo}", lw_teclado(filas), html=True)
        return
    w["items"] = items
    w["texto"] = envio_leads.mensaje_whatsapp(w, items, prendas, zonas, especialidades, tipos_maquina)
    guardar_estado()
    nuevos = datos.get("nuevos", len(items))
    aviso = f"Hay {nuevos} sin enviar a este numero" + (f" (de {datos['total']})" if datos.get("total", 0) > nuevos else "")
    restantes = envio_leads.TOPE_DIA - lw_hoy()
    texto = (cabeza + f"{aviso}. Le llegara asi:\n\n<blockquote expandable>{esc(w['texto'])}</blockquote>\n\n"
             f"Sale desde el WhatsApp del monitor - hoy quedan {restantes} envios.")
    teclado = {"inline_keyboard": [[boton(f"Enviar {len(items)} a {envio_leads.bonito(w['tel'])}", "lw:enviar")],
                                   [boton("Cambiar filtros", "lw:atras"), boton("Cancelar", "lw:x")]]}
    editar(chat, mid, texto, teclado, html=True)


def lw_inicio(chat, argumento=""):
    """Boton Enviar leads o /enviar [numero tipo prenda zona cantidad]."""
    prendas, zonas, especialidades, tipos_maquina = lw_catalogos()
    w = envio_leads.leer_atajo(argumento, prendas, zonas, especialidades, tipos_maquina) if argumento else {}
    if w and w.get("tipo"):
        ESTADO["lw"] = w
        lw_vista_previa(chat)
        return
    if w:
        ESTADO["lw"] = {"tel": w["tel"]}
    else:
        ESTADO["lw"] = {}
        if argumento:
            enviar(chat, "No vi un celular de 9 digitos. Ej.: /enviar 982878896 talleres polos gamarra 10")
    lw_panel(chat)


def lw_texto(chat, texto, paso):
    """Respuesta escrita: numero, zona o marca."""
    w = ESTADO.setdefault("lw", {})
    if paso == "lw_numero":
        tel = envio_leads.normalizar_numero(texto)
        if not tel:
            enviar(chat, "Ese no es un celular de 9 digitos (ej.: 982 878 896). Escribelo otra vez o /cancelar.")
            ESTADO["esperando"], ESTADO["esperando_desde"] = "lw_numero", time.time()
            guardar_estado()
            return
        w["tel"] = tel
    elif paso == "lw_marca":
        w["marca"] = texto.strip()[:40]
    else:
        _, zonas, _, _ = lw_catalogos()
        buscado = envio_leads.plano(texto)
        slug = next((s for s, n in zonas.items() if buscado and buscado in envio_leads.plano(n)), "")
        if not slug:
            enviar(chat, "No encontre esa zona. Escribe otra o elige un boton.")
            ESTADO["esperando"], ESTADO["esperando_desde"] = "lw_zona", time.time()
            guardar_estado()
            return
        w["zona"] = slug
    ESTADO.pop("esperando", None)
    lw_panel(chat)


def lw_enviar(chat, mid):
    w = ESTADO.get("lw") or {}
    if not w.get("texto") or not w.get("tel"):
        editar(chat, mid, "Ese envio ya no esta. Toca Enviar leads otra vez.")
        return
    if ESTADO.get("lw_enviando") and time.time() - ESTADO["lw_enviando"] < 900:
        enviar(chat, "Ya hay un envio en curso; espera que termine.")
        return
    if lw_hoy() >= envio_leads.TOPE_DIA:
        editar(chat, mid, f"Ya van {envio_leads.TOPE_DIA} envios hoy. Manana sigo (cuido que WhatsApp no bloquee el numero).")
        return
    os.makedirs(ENVIOS_WA, exist_ok=True)
    ruta = os.path.join(ENVIOS_WA, f"{timezone.localtime():%Y%m%d_%H%M%S}_{w['tel']}.json")
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump({"marca": MONITOR_MARCA, "tel": w["tel"], "texto": w["texto"], "claves": [x["clave"] for x in w["items"]]},
                  archivo, ensure_ascii=False)
    try:
        proceso = subprocess.Popen([MONITOR_PY, ENVIAR_WA, ruta], cwd=MONITOR_DIR, creationflags=NO_WINDOW,
                                   env={k: v for k, v in os.environ.items() if k != "__PYVENV_LAUNCHER__"},
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        editar(chat, mid, f"No pude abrir WhatsApp: {error}")
        return
    ESTADO["lw_enviando"] = time.time()
    guardar_estado()
    editar(chat, mid, f"Enviando {len(w['items'])} leads a {envio_leads.bonito(w['tel'])} por WhatsApp.\n"
           "Te aviso con la captura (1-3 min).")
    threading.Thread(target=lw_vigilar, args=(chat, proceso, ruta, dict(w)), daemon=True).start()


def lw_vigilar(chat, proceso, ruta, w):
    try:
        proceso.wait(timeout=900)
    except subprocess.TimeoutExpired:
        proceso.kill()
    ESTADO.pop("lw_enviando", None)
    try:
        with open(ruta, encoding="utf-8") as archivo:
            r = json.load(archivo)
    except (OSError, ValueError):
        r = {}
    tel = envio_leads.bonito(w["tel"])
    if r.get("resultado") == "enviado":
        hoy = f"{timezone.localdate():%Y-%m-%d}"
        ESTADO["lw_hoy"] = {"fecha": hoy, "n": lw_hoy() + 1}
        enviados = ESTADO.setdefault("lw_enviados", {})
        enviados[w["tel"]] = (enviados.get(w["tel"], []) + [x["clave"] for x in w["items"]])[-2000:]
        numeros = [w["tel"]] + [t for t in ESTADO.get("lw_numeros", []) if t != w["tel"]]
        ESTADO["lw_numeros"] = numeros[:5]
        ESTADO["lw_ultimo"] = {k: w.get(k) for k in ("tel","tipo","prenda","especialidad","tipo_maquina","marca","zona","cantidad") if k in w}
        texto = f"Enviados {len(w['items'])} leads a {tel}. {r.get('detalle', '')}".strip()
        teclado = {"inline_keyboard": [[boton(f"Mandarle {w.get('cantidad', 10)} mas", "lw:mas")],
                                       [boton("Otro envio", "lw:nuevo")]]}
    else:
        texto = f"No se envio a {tel}: {r.get('detalle') or 'el proceso se corto'}"
        teclado = {"inline_keyboard": [[boton("Reintentar", "lw:ver"), boton("Otro envio", "lw:nuevo")]]}
    guardar_estado()
    log(f"enviar leads WA {w['tipo']} x{len(w['items'])}: {r.get('resultado', 'sin resultado')}")
    captura = r.get("captura")
    if captura and os.path.isfile(captura):
        try:
            import requests
            with open(captura, "rb") as foto:
                requests.post(API + "sendPhoto", data={"chat_id": chat, "caption": texto[:1000],
                              "reply_markup": json.dumps(teclado)}, files={"photo": foto}, timeout=60)
            return
        except Exception as error:  # noqa: BLE001
            log(f"captura WA no enviada: {type(error).__name__}")
    enviar(chat, texto, teclado)


def lw_callback(chat, mid, accion):
    w = ESTADO.setdefault("lw", {})
    clave, _, valor = accion.partition(":")
    if clave == "x":
        ESTADO.pop("lw", None)
        ESTADO.pop("esperando", None)
        guardar_estado()
        editar(chat, mid, "Cancelado.")
        return
    if clave == "enviar":
        lw_enviar(chat, mid)
        return
    if clave == "nuevo":
        ESTADO["lw"] = {}
        lw_panel(chat)
        return
    if clave == "mas":
        ESTADO["lw"] = dict(ESTADO.get("lw_ultimo") or {})
        if not ESTADO["lw"].get("tipo"):
            lw_panel(chat)
            return
        lw_vista_previa(chat)
        return
    if clave == "ver":
        lw_panel(chat, mid)
        return
    if clave == "atras":
        w.pop("items", None)
        w.pop("texto", None)
        pasos = envio_leads.pasos_de(w.get("tipo") or "clientes")
        for paso in reversed(pasos):
            if paso in w and paso not in ("tel",):
                w.pop(paso)
                break
        if not any(p in w for p in pasos if p != "tel"):
            # volver a tipo si ya no quedan filtros
            pass
        ESTADO.pop("esperando", None)
    elif clave == "tel":
        w["tel"] = envio_leads.normalizar_numero(valor)
    elif clave == "tipo":
        w["tipo"] = valor
        # limpiar filtros de otros tipos
        for k in ("prenda","especialidad","tipo_maquina","marca","zona","cantidad"):
            w.pop(k, None)
    elif clave == "prenda":
        w["prenda"] = "" if valor == "*" else valor
    elif clave == "esp":
        w["especialidad"] = "" if valor == "*" else valor
    elif clave == "maq":
        w["tipo_maquina"] = "" if valor == "*" else valor
    elif clave == "marca":
        w["marca"] = "" if valor == "*" else valor
        ESTADO.pop("esperando", None)
    elif clave == "zona":
        w["zona"] = "" if valor == "*" else valor
        ESTADO.pop("esperando", None)
    elif clave == "cant":
        w["cantidad"] = int(valor) if valor.isdigit() else 10
    w.pop("items", None)
    guardar_estado()
    lw_panel(chat, mid)


COMANDOS_TEXTO = {
    "/start": cmd_menu,
    "/menu": cmd_menu,
    "/ayuda": cmd_ayuda,
    "/help": cmd_ayuda,
    "/estado": cmd_estado,
    "/reporte": cmd_reporte,
    "/pico": cmd_pico,
    "/visitas": cmd_visitas,
    "/clave": cmd_clave,
    "/frecuencia": cmd_frecuencia,
    "/lanzar": cmd_lanzar,
    "/progreso": cmd_progreso,
    "/actualizar": cmd_actualizar,
    "/lead": cmd_lead,
    "/leads_buzon": cmd_leads_buzon,
    "/sincronizar_buzon": cmd_actualizar,  # la actualización ya carga el buzón
    "/enviar": lw_inicio,
    "/buscar": cmd_buscar,
    "/fichas": cmd_fichas,
    "/avisos": cmd_avisos,
    "/usuarios": cmd_usuarios,
    "/activos": cmd_activos,
    "/verificar": cmd_verificar,
    "/cancelar": cmd_cancelar,
    "/cancel": cmd_cancelar,
    "/logs": cmd_logs,
    "/admin": cmd_admin,
    "/nuevo": cmd_nuevo,
    "/detener": cmd_detener,
}

BOTONES_TEXTO = {
    "🤖 Instrucción": lambda c, a: enviar(c, *panel_agente()),
    "📊 Estado": cmd_estado,
    "🔄 Actualizar": cmd_actualizar,
    "📈 Progreso": cmd_progreso,
    "➕ Cargar lead": cmd_lead,
    "📤 Enviar leads": lw_inicio,
    "📥 Leads buzón central": cmd_leads_buzon,
    "🔎 Buscar": cmd_buscar,
    "📁 Fichas": cmd_fichas,
    "📣 Avisos": cmd_avisos,
    "👥 Usuarios": cmd_usuarios,
    "✅ Verificar": lambda c, a: cmd_verificar(c),
    "⚙️ Más": lambda c, a: enviar(c, *panel_mas()),
    "⏰ Horas pico": cmd_pico,
    "👀 Visitas hoy": cmd_visitas,
    "❓ Ayuda": cmd_ayuda,
}

ACCIONES = {
    "a:menu": lambda c, a: cmd_menu(c),
    "a:ayuda": lambda c, a: cmd_ayuda(c),
    "a:estado": lambda c, a: cmd_estado(c),
    "a:lanzar": lambda c, a: cmd_lanzar(c),
    "a:pico": lambda c, a: cmd_pico(c),
    "a:visitas": lambda c, a: cmd_visitas(c),
    "a:frecuencia": lambda c, a: cmd_frecuencia(c),
    "a:progreso": lambda c, a: cmd_progreso(c),
    "a:actualizar": lambda c, a: cmd_actualizar(c),
    "a:lead": lambda c, a: cmd_lead(c),
    "a:buscar": lambda c, a: cmd_buscar(c),
    "a:fichas": lambda c, a: cmd_fichas(c),
    "a:avisos": lambda c, a: cmd_avisos(c),
    "a:usuarios": lambda c, a: cmd_usuarios(c),
    "a:activos": lambda c, a: cmd_activos(c),
    "a:logs": lambda c, a: cmd_logs(c),
    "a:admin": lambda c, a: cmd_admin(c),
}


def manejar_actualizacion(actualizacion):
    if "callback_query" in actualizacion:
        try:
            manejar_callback(actualizacion["callback_query"])
        except Exception as error:
            log(f"error manejando botón: {type(error).__name__}: {error}")
            enviar(OWNER_ID, f"⚠️ Error con ese botón: {error}")
        return
    mensaje = actualizacion.get("message") or {}
    chat = mensaje.get("chat", {}).get("id")
    if chat != OWNER_ID:
        return
    try:
        manejar_texto(chat, mensaje)
    except Exception as error:
        log(f"error manejando mensaje: {type(error).__name__}: {error}")
        enviar(chat, f"⚠️ Error: {error}")


PUERTO_CANDADO = 47831  # Claude 29-11-2026: un solo bot (regla «un servicio = un proceso»)


def tomar_candado():
    """Reserva un puerto local mientras el bot vive. Si otro bot ya lo tiene, devuelve None y este se cierra.
    Si el bot muere (aunque sea de golpe, como cuando se cae el disco D:), Windows libera el puerto solo."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", PUERTO_CANDADO))
        s.listen(1)
        return s
    except OSError:
        s.close()
        return None


def main():
    candado = tomar_candado()
    if candado is None:
        log("ya hay otro bot de ChambaTex corriendo: este se cierra")
        return
    iniciado = False
    desplazamiento = 0
    errores = 0
    espera = 1
    while True:
        try:
            if errores:
                time.sleep(espera)
                espera = min(espera * 2, 30)
            if not iniciado:
                if not TOKEN:
                    raise ConnectionError("sin TELEGRAM_TOKEN en telegram_bot/.env")
                yo = tg("getMe", timeout=20)
                if not yo:
                    raise ConnectionError("no pude hablar con Telegram")
                tg("setMyCommands", {"commands": COMANDOS}, timeout=20)
                log(f"iniciado @{yo.get('username', '?')}")
                if errores:
                    log("Telegram reconectado")
                iniciado = True
                errores = 0
                espera = 1

            actualizaciones = tg("getUpdates", {
                "offset": desplazamiento, "timeout": 30,
                "allowed_updates": ["message", "callback_query"],
            }, timeout=45)
            if actualizaciones is None:
                raise ConnectionError("getUpdates no respondió")
            escribir_latido("ok")
            if errores:
                log("Telegram reconectado")
            errores = 0
            espera = 1
            for actualizacion in actualizaciones:
                desplazamiento = actualizacion["update_id"] + 1
                manejar_actualizacion(actualizacion)
            try:
                revisar_propuestas_verificar()
            except Exception as error:  # nunca puede detener el bot
                log(f"propuestas verificación: {type(error).__name__}: {error}")
        except Exception as error:
            errores += 1
            try:
                escribir_latido("sin_red", errores)
            except Exception:
                pass
            if errores == 1 or (iniciado and errores % 20 == 0):
                try:
                    log(f"bucle: {type(error).__name__}: {error}")
                except Exception:
                    pass


if __name__ == "__main__":
    main()
