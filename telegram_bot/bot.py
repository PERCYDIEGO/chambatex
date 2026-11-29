import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from html import escape

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(BASE)
sys.path.insert(0, PROJECT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from avisos.models import Aviso
from cuentas.models import Usuario, normalizar_celular
from directorio import carga_manual
from directorio.models import Perfil, Zona
from django.db.models import Count, Q
from django.utils import timezone
from sitio.models import Actualizacion, Configuracion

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
PROD_URL = CFG.get("PROD_URL", "https://chambatex.vercel.app")
ADMIN_RUTA = CFG.get("ADMIN_RUTA", "panel-7385270d0317")
ESTADO_PATH = os.path.join(BASE, "estado.json")
LOG_PATH = os.path.join(BASE, "bot.log")
FOTOS = {}


def log(texto):
    with open(LOG_PATH, "a", encoding="utf-8") as archivo:
        archivo.write(f"{timezone.now():%Y-%m-%d %H:%M:%S} {texto}\n")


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


def tg(method, params=None, timeout=60):
    if not TOKEN:
        return None
    datos = json.dumps(params or {}, ensure_ascii=False).encode("utf-8")
    peticion = urllib.request.Request(API + method, data=datos, headers={"Content-Type": "application/json"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                resultado = json.loads(respuesta.read().decode("utf-8"))
            if not resultado.get("ok"):
                log(f"Telegram {method}: {resultado.get('description', 'sin detalle')}")
                return None
            return resultado["result"]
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
        [{"text": "⚙️ Más"}],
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
    {"command": "actualizar", "description": "Pedir carga de leads"},
    {"command": "progreso", "description": "Ver porcentaje de la carga"},
    {"command": "lead", "description": "Cargar un lead a mano"},
    {"command": "buscar", "description": "Buscar fichas por texto"},
    {"command": "fichas", "description": "Contar fichas"},
    {"command": "avisos", "description": "Contar avisos"},
    {"command": "usuarios", "description": "Últimas cuentas creadas"},
    {"command": "verificar", "description": "Confirmar el celular de una cuenta"},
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
    partes = [str(texto)[i:i + TG_LIMIT] for i in range(0, len(str(texto)), TG_LIMIT)] or [""]
    for indice, parte in enumerate(partes):
        datos = {"chat_id": chat, "text": parte if html else esc(parte)}
        if html:
            datos["parse_mode"] = "HTML"
        if teclado and indice == len(partes) - 1:
            datos["reply_markup"] = teclado
        tg("sendMessage", datos, timeout=20)


def editar(chat, mensaje, texto, teclado=None, html=False):
    datos = {"chat_id": chat, "message_id": mensaje, "text": str(texto)[:TG_LIMIT]}
    if html:
        datos.update(parse_mode="HTML")
    else:
        datos["text"] = esc(datos["text"])
    if teclado:
        datos["reply_markup"] = teclado
    tg("editMessageText", datos, timeout=20)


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
             [boton("🛑 Detener", "a:stop") if AGENTE.ocupado else boton("📁 Abrir carpeta", "a:folder")],
             [boton("📊 Estado", "a:estado"), boton("⚙️ Más", "a:mas")]]
    return texto, {"inline_keyboard": filas}


def panel_mas():
    return "<b>⚙️ Menú completo</b>", {"inline_keyboard": [
        [boton("📊 Estado", "a:estado"), boton("📈 Progreso", "a:progreso")],
        [boton("🔄 Actualizar", "a:actualizar"), boton("➕ Cargar lead", "a:lead")],
        [boton("🔎 Buscar", "a:buscar"), boton("📁 Fichas", "a:fichas")],
        [boton("📣 Avisos", "a:avisos"), boton("📜 Logs", "a:logs")],
        [boton("👥 Usuarios", "a:usuarios"), boton("✅ Verificar celular", "v:pedir")],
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
           "Solo obedezco a Percy.\n"
           "Para empezar de cero: /nuevo. Para frenar al agente: /detener.", MAIN_KB, html=True)


def cmd_estado(chat, _=""):
    enviar(chat, texto_estado(), {"inline_keyboard": [[boton("🔄 Actualizar", "a:actualizar"),
                                                         boton("📈 Progreso", "a:progreso")]]}, html=True)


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
        cuando = "La PC la toma en unos 10 minutos."
    enviar(chat, f"✅ Pedí la carga #{pk}. {cuando}\n"
           "Te aviso el avance por aquí. Mira también con /progreso.", MAIN_KB)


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


def cmd_cancelar(chat, _=""):
    borrar_wizard(chat)
    ESTADO.pop("verificar", None)
    ESTADO.pop("esperando", None)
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
    with urllib.request.urlopen(ARCHIVO + archivo["file_path"], timeout=60) as respuesta:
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
    if paso == "zona_texto":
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
    try:
        perfil, aviso, nuevo = carga_manual.cargar(
            tipo=w.get("tipo", "taller"), texto=w.get("texto", ""), zona=zona,
            whatsapp=w.get("whatsapp", ""), foto=io.BytesIO(foto) if foto else None)
    except Exception as error:
        editar(chat, mensaje, f"⚠️ No se pudo guardar: {esc(error)}", html=True)
        return
    borrar_wizard(chat)
    enlace = aviso.get_absolute_url() if aviso else perfil.get_absolute_url()
    editar(chat, mensaje, f"✅ Guardado: {esc(aviso.titulo if aviso else perfil.nombre)}")
    enviar(chat, f"Abre la ficha: {esc(PROD_URL + enlace)}", MAIN_KB, html=True)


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
    if esperando == "buscar":
        ESTADO.pop("esperando", None)
        guardar_estado()
        cmd_buscar(chat, texto)
        return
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
    if datos.startswith("v:"):
        manejar_verificacion(chat, mid, datos[2:])
        return
    if datos == "x:cancel":
        borrar_wizard(chat)
        editar(chat, mid, "Cancelado.", MAIN_KB)
        return
    if datos.startswith("lead:tipo:"):
        ESTADO["wizard"] = {"paso": "zona", "tipo": datos.split(":", 2)[2]}
        guardar_estado()
        texto, teclado = panel_zonas()
        editar(chat, mid, texto, teclado, html=True)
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


COMANDOS_TEXTO = {
    "/start": cmd_menu,
    "/menu": cmd_menu,
    "/ayuda": cmd_ayuda,
    "/help": cmd_ayuda,
    "/estado": cmd_estado,
    "/progreso": cmd_progreso,
    "/actualizar": cmd_actualizar,
    "/lead": cmd_lead,
    "/buscar": cmd_buscar,
    "/fichas": cmd_fichas,
    "/avisos": cmd_avisos,
    "/usuarios": cmd_usuarios,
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
    "🔎 Buscar": cmd_buscar,
    "📁 Fichas": cmd_fichas,
    "📣 Avisos": cmd_avisos,
    "👥 Usuarios": cmd_usuarios,
    "✅ Verificar": lambda c, a: cmd_verificar(c),
    "⚙️ Más": lambda c, a: enviar(c, *panel_mas()),
    "❓ Ayuda": cmd_ayuda,
}

ACCIONES = {
    "a:menu": lambda c, a: cmd_menu(c),
    "a:ayuda": lambda c, a: cmd_ayuda(c),
    "a:estado": lambda c, a: cmd_estado(c),
    "a:progreso": lambda c, a: cmd_progreso(c),
    "a:actualizar": lambda c, a: cmd_actualizar(c),
    "a:lead": lambda c, a: cmd_lead(c),
    "a:buscar": lambda c, a: cmd_buscar(c),
    "a:fichas": lambda c, a: cmd_fichas(c),
    "a:avisos": lambda c, a: cmd_avisos(c),
    "a:usuarios": lambda c, a: cmd_usuarios(c),
    "a:logs": lambda c, a: cmd_logs(c),
    "a:admin": lambda c, a: cmd_admin(c),
}


def manejar_actualizacion(actualizacion):
    if "callback_query" in actualizacion:
        manejar_callback(actualizacion["callback_query"])
        return
    mensaje = actualizacion.get("message") or {}
    chat = mensaje.get("chat", {}).get("id")
    if chat != OWNER_ID:
        return
    try:
        manejar_texto(chat, mensaje)
    except Exception as error:
        log(f"error manejando mensaje: {type(error).__name__}: {error}")
        enviar(chat, f"⚠️ Error: {esc(error)}")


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
    if not TOKEN:
        log("sin TELEGRAM_TOKEN en telegram_bot/.env")
        return
    yo = tg("getMe", timeout=20)
    if not yo:
        log("no pude hablar con Telegram")
        return
    tg("setMyCommands", {"commands": COMANDOS}, timeout=20)
    log(f"iniciado @{yo.get('username', '?')}")
    desplazamiento = 0
    while True:
        try:
            actualizaciones = tg("getUpdates", {
                "offset": desplazamiento, "timeout": 30,
                "allowed_updates": ["message", "callback_query"],
            }, timeout=45) or []
            for actualizacion in actualizaciones:
                desplazamiento = actualizacion["update_id"] + 1
                manejar_actualizacion(actualizacion)
        except Exception as error:
            log(f"bucle: {type(error).__name__}: {error}")
            time.sleep(5)


if __name__ == "__main__":
    main()
