"""Lanza la publicidad de ChambaTex a Facebook y WhatsApp.

Elige uno de los 5 videos (uno por público):
- En WhatsApp, usa el tema fijado con --temas o lee los mensajes recientes del grupo
  para elegir el video (clientes, maquinista, personal, máquina compra/venta).
  Si el grupo no tiene tema (o ese video ya llegó al tope), elige al azar con los
  pesos de `publicidad/pesos.json`.
- En Facebook, lee las últimas publicaciones de cada grupo y elige el video por
  el tema detectado (clientes, maquinista, personal, máquinas). Si no hay tema
  claro, elige al azar con los pesos. `--video` fuerza uno.

La estructura de grupos sale de `publicidad/campanas_video/chambatex-video-leads.json`;
el video y su texto se sobreescriben según el elegido. Respeta la pausa, los topes
diarios y los descansos por grupo de `armar_plan`.

Uso:
    python publicidad/lanzar_publicidad.py --simular
    python publicidad/lanzar_publicidad.py --redes facebook whatsapp
    python publicidad/lanzar_publicidad.py --video personal --simular
    python publicidad/lanzar_publicidad.py --mensajes "busco taller para polos"
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

PROYECTO = Path(__file__).resolve().parent.parent
PUBLICIDAD = PROYECTO / "publicidad"
BASE_CAMP = PUBLICIDAD / "campanas_video" / "chambatex-video-leads.json"

sys.path.insert(0, str(PUBLICIDAD))
from pesos import (  # noqa: E402
    cargar_estado,
    cargar_pesos,
    cargar_videos,
    elegir_video,
    elegir_video_para_textos,
    explicar_tema,
    video_por_defecto,
    mensaje_de_video,
    puedo_publicar,
    registrar_publicacion,
    sumar_publicacion,
    video_por_tema,
)

LOG = PROYECTO / "publicidad" / "logs" / f"lanzar_publicidad_{datetime.now():%Y%m%d}.log"
LOG.parent.mkdir(parents=True, exist_ok=True)

REDES_VALIDAS = {"facebook", "whatsapp"}


class Tee:
    def __init__(self, *flujos):
        self.flujos = flujos

    def write(self, texto):
        for flujo in self.flujos:
            flujo.write(texto)
            flujo.flush()

    def flush(self):
        for flujo in self.flujos:
            flujo.flush()


def ruta_absoluta(video: dict) -> str:
    return str((PROYECTO / video["ruta"]).resolve())


def avisar(captura_telegram, texto: str) -> None:
    if os.environ.get("CHAMBATEX_SIN_TELEGRAM"):
        print(f"[telegram omitido] {texto}")
        return
    captura_telegram.enviar_texto(texto, bot="chambatex")


SLUG_VIDEO = {"maquinista": "chamba", "clientes": "taller", "personal": "personal",
              "maquinas_compra": "maquinas", "maquinas_venta": "vender",
              "presentacion": "chambatex"}  # = sitio.views.DESTINO_VIDEO


def enlace_video(video_id: str, red: str) -> str:
    """www.chambatex.pe/w/chamba (WhatsApp) o /f/chamba (Facebook): abre la sección del video y anota de dónde vino."""
    slug = SLUG_VIDEO.get(video_id)
    return f"www.chambatex.pe/{'f' if red == 'facebook' else 'w'}/{slug}" if slug else "www.chambatex.pe"


def armar_campana(video: dict, red: str = "whatsapp") -> dict:
    camp = json.loads(BASE_CAMP.read_text(encoding="utf-8"))
    camp["id"] = f"chambatex-video-{video['id']}"
    camp["cartel"] = "fijo"
    camp["imagenes"] = [ruta_absoluta(video)]
    camp["video_whatsapp"] = ruta_absoluta(video)
    datos = dict(camp.get("datos") or {})
    enlace = enlace_video(video["id"], red)
    datos["web"] = enlace
    texto = mensaje_de_video(video["id"]) or "Mira el video: www.chambatex.pe"
    datos["mensajes"] = [texto.replace("www.chambatex.pe", enlace, 1)]
    camp["datos"] = datos
    return camp


def datos_grupo_fb(grupo: str) -> tuple[str, str]:
    """Devuelve el identificador y la URL de un grupo recibido del monitor."""
    grupo = grupo.removeprefix("facebook:")
    url = urlsplit(grupo)
    if url.scheme in ("http", "https"):
        ruta = url.path.partition("/groups/")[2]
        return ruta.split("/", 1)[0] or grupo, grupo
    return grupo, f"https://www.facebook.com/groups/{grupo}"


def armar_plan_fb(publicar_mod, campana: dict, cfg: dict, grupos: list[str] | None) -> list[dict]:
    if grupos is None:
        return publicar_mod.armar_plan([campana], cfg, None)

    # Si se especifican grupos, crear un plan solo para ellos con las URLs resueltas
    catalogo = publicar_mod.hx_json.leer(publicar_mod.GRUPOS).get("grupos", [])
    nombres_por_id = {}
    for grupo in catalogo:
        nombre = grupo.get("nombre", "")
        for campo in ("id", "url"):
            if grupo.get(campo):
                nombres_por_id[datos_grupo_fb(str(grupo[campo]))[0]] = nombre

    items = []
    vistos = set()
    for grupo in grupos:
        identificador, url = datos_grupo_fb(grupo)
        if identificador in vistos:  # el monitor puede mandar el ID y la URL del mismo grupo
            continue
        vistos.add(identificador)
        nombre = nombres_por_id.get(identificador, identificador)
        items.append({
            "grupo": nombre,
            "clave": nombre,
            "codigo": nombre,
            "url": url,
            "campana": campana,
        })

    # El planificador aplica cupos y descansos usando el nombre del grupo.
    return items


def repartir_videos(plan: list[dict], videos: list[dict], pesos: dict, estado: dict, red: str, tope: int,
                    forzado: str | None, publicar_mod) -> list[str]:
    """Percy 02-12-2026: «¿por qué mandas solo una misma publicidad?». A cada grupo de la tanda le toca un video
    distinto: por peso, sin repetir hasta usar todos y saltando los que llegaron al tope. --video fuerza uno."""
    import random
    import plantillas

    por_id = {v["id"]: v for v in videos}
    usados_tanda: list[str] = []
    elegidos: list[str] = []
    for entrega in plan:
        if forzado and forzado in por_id:
            vid = forzado
        else:
            libres = {k: p for k, p in pesos.items() if k in por_id and k not in usados_tanda}
            if not libres:  # ya se usaron todos: empieza otra vuelta
                usados_tanda.clear()
                libres = {k: p for k, p in pesos.items() if k in por_id}
            con_cupo = {k: p for k, p in libres.items()
                        if puedo_publicar(estado, video_id=k, red=red, tope=tope)} or libres
            vid = random.choices(list(con_cupo), weights=[max(p, 0.01) for p in con_cupo.values()], k=1)[0]
        usados_tanda.append(vid)
        elegidos.append(vid)
        camp = armar_campana(por_id[vid], red)
        entrega["campana"] = camp
        entrega["texto"] = plantillas.texto_para_grupo(camp, entrega["grupo"]).replace("*", "")
        entrega["imagenes"] = publicar_mod.imagenes_de(camp)
    return elegidos


def elegido(videos: list[dict], pesos: dict, estado: dict, red: str, tope: int,
            mensajes: str, forzado: str | None) -> dict:
    if forzado:
        elegido_id = forzado
    else:
        tema = video_por_tema(mensajes, videos) if mensajes else None
        elegido_id = elegir_video(pesos, estado, red, tope=tope, tema_video=tema)
    for video in videos:
        if video["id"] == elegido_id:
            return video
    return videos[0]


def _grupo_de_item(item: dict) -> dict:
    return {
        "id": item.get("id", ""),
        "nombre": item["grupo"],
        "codigo": item["codigo"],
        "url": item["url"],
    }


def _tema_fijado(item: dict, temas: dict, ids: set[str]) -> str | None:
    for clave in (item["clave"], item["grupo"]):
        tema = temas.get(clave)
        if isinstance(tema, str) and tema in ids:
            return tema
    return None


def vista_simulada(plan: list[dict], videos: list[dict], pesos_wa: dict, estado: dict,
                   tope: int, forzado: str | None, mensajes: str, temas: dict | None = None) -> None:
    """Muestra, sin abrir el navegador, el video que tocaría a cada grupo.

    Usa el tema fijado para cada grupo o el que se detecte en `--mensajes`.
    El azar es estable por grupo y el tope avanza en una copia del estado.
    """
    import copy
    import hashlib
    import random

    if not plan:
        return
    estado_sim = copy.deepcopy(estado)
    temas = temas or {}
    ids = {v["id"] for v in videos if v["id"] in pesos_wa}
    print("")
    print("  (simulación por grupo: sin leer el contexto real; en el envío real cada")
    print("   grupo usa el tema fijado o el de sus mensajes recientes y, si no hay, los pesos)")
    fuente = [mensajes] if mensajes else []
    for item in plan:
        if forzado:
            video_id = forzado
        else:
            semilla = int(hashlib.md5(item["clave"].encode("utf-8")).hexdigest(), 16)
            tema = _tema_fijado(item, temas, ids) or video_por_tema(fuente, videos)
            video_id = elegir_video(
                pesos_wa, estado_sim, "whatsapp", tope=tope,
                rng=random.Random(semilla), tema_video=tema,
            )
        sumar_publicacion(estado_sim, video_id=video_id, red="whatsapp")
        print(f"    {item['grupo']}  ->  {video_id}")


@contextlib.contextmanager
def solo_envios_chambatex(whatsapp_estado):
    """ChambaTex es aparte de Hipertex (Percy, 01-12-2026): su tope diario y sus reglas por
    grupo cuentan solo los envíos de ChambaTex, aunque salgan del mismo WhatsApp.

    Se filtra solo la LECTURA mientras se arma/muestra el plan; `registrar` nunca corre
    aquí dentro, así no se pierde ningún envío de Hipertex del archivo.
    """
    original = whatsapp_estado.cargar

    def cargar_chambatex():
        datos = dict(original())
        datos["enviados"] = [e for e in datos.get("enviados", [])
                             if str(e.get("campana", "")).startswith("chambatex")]
        return datos

    whatsapp_estado.cargar = cargar_chambatex
    try:
        yield
    finally:
        whatsapp_estado.cargar = original


WA_PAUSA = PROYECTO / "publicidad" / "wa_pausa.json"


def _pid_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name != "nt":
        return True
    import ctypes

    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    codigo = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))
    ctypes.windll.kernel32.CloseHandle(h)
    return codigo.value == 259


CANDADOS = PROYECTO / "publicidad" / ".lanzando"
MAX_HORAS_TANDA = 8


def _tomar_candado(red: str) -> bool:
    """False si otra tanda viva ya esta publicando en esa red.

    Dos publicadores con el mismo perfil de WhatsApp/Facebook se pelean por la
    ventana (el segundo cierra la pagina del primero: "Target page, context or
    browser has been closed") y ademas duplican anuncios. Un solo candado por red
    evita que el boton se pueda apretar dos veces o que coincida con una tarea.
    """
    CANDADOS.mkdir(parents=True, exist_ok=True)
    ruta = CANDADOS / f"{red}.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        pid = int(datos.get("pid") or 0)
        edad = time.time() - ruta.stat().st_mtime
    except (OSError, ValueError, TypeError):
        pid, edad = 0, 0.0
    if pid and _pid_vivo(pid) and edad < MAX_HORAS_TANDA * 3600:
        print(f"  [aviso] ya hay una publicacion de {red} en curso (pid {pid}, "
              f"hace {edad / 60:.0f} min): no lanzo otra para no pelear por el perfil.")
        return False
    ruta.write_text(json.dumps({
        "pid": os.getpid(), "red": red,
        "desde": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }), encoding="utf-8")
    return True


def _soltar_candado(red: str) -> None:
    ruta = CANDADOS / f"{red}.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if int(datos.get("pid") or 0) != os.getpid():
            return
    except (OSError, ValueError, TypeError):
        pass
    ruta.unlink(missing_ok=True)


@contextlib.contextmanager
def pedir_whatsapp_a_la_escucha():
    """La escucha de Hipertex (monitor.py, «WhatsApp en vivo») usa el MISMO WhatsApp Web.
    WhatsApp solo deja una pestaña activa: si no se le pide que ceda, recarga la suya y le
    quita la sesión al publicador a mitad del envío («no se encontró el grupo», «no se pudo
    enviar»; bug 01-12-2026). Mismo aviso que telegram_bot.py de Hipertex; con origen «cola»
    + pid, la escucha solo cede mientras este proceso viva (si se cae, no queda trabada).
    """
    import time

    propio = False
    if WA_PAUSA.exists():
        # Aviso viejo de una tanda nuestra que ya terminó (su pid murió): se reemplaza.
        try:
            viejo = json.loads(WA_PAUSA.read_text(encoding="utf-8"))
            if viejo.get("quien") == "chambatex-publicidad" and not _pid_vivo(int(viejo.get("pid") or 0)):
                WA_PAUSA.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError):
            pass
    if not WA_PAUSA.exists():
        try:
            WA_PAUSA.write_text(json.dumps({
                "origen": "cola", "pid": os.getpid(), "quien": "chambatex-publicidad",
                "desde": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            }), encoding="utf-8")
            propio = True
            print("  Pido a la escucha de Hipertex que ceda WhatsApp Web (vuelve sola al terminar)...")
            time.sleep(12)  # la escucha lo mira cada 3 s y cierra su pestaña
        except OSError as exc:
            print(f"  [aviso] no pude pedir a la escucha que ceda WhatsApp: {exc}")
    try:
        yield
    finally:
        if propio:
            WA_PAUSA.unlink(missing_ok=True)


PUBLICO_DE_VIDEO = {
    "clientes": "clientes (buscan taller)",
    "maquinista": "maquinistas (buscan chamba)",
    "personal": "talleres que buscan personal",
    "maquinas_compra": "quienes buscan máquina",
    "maquinas_venta": "quienes venden máquina",
    "presentacion": "todos (presentación general de ChambaTex)",
}


def motivo_eleccion(video_id: str, textos: list[str], videos: list[dict], forzado: str | None) -> str:
    """Texto corto para Telegram: por qué este grupo recibió este video (Percy, 01-12-2026)."""
    publico = PUBLICO_DE_VIDEO.get(video_id, video_id)
    if forzado:
        return f"📌 Motivo: video de {publico} elegido a mano al lanzar."
    leidos = sum(1 for t in textos if str(t).strip())
    general = video_id == video_por_defecto(videos)  # Percy 08-12-2026: sin tema va la presentación general
    if not leidos:
        if general:
            return "🎬 Motivo: no pude leer los mensajes del grupo; va la presentación general (por defecto)."
        return (f"🎲 Motivo: no pude leer los mensajes del grupo; va el video de {publico} "
                "por peso (más peso a clientes, personal y maquinistas).")
    tema = explicar_tema(textos, videos)
    if not tema:
        if general:
            return (f"🎬 Motivo: en los últimos {leidos} mensajes no hablan de un tema de los otros videos; "
                    "va la presentación general (por defecto).")
        return (f"🎲 Motivo: en los últimos {leidos} mensajes no hay un tema claro; va el video de "
                f"{publico} por peso (más peso a clientes, personal y maquinistas).")
    frases = ", ".join(f"«{f}»" for f in tema["frases"])
    ejemplo = f"\n💬 Ej.: «{tema['ejemplo']}»" if tema["ejemplo"] else ""
    if tema["video"] != video_id:
        otro = PUBLICO_DE_VIDEO.get(tema["video"], tema["video"])
        return (f"🎯 Motivo: el grupo habla de {otro} ({frases}), pero ese video ya llegó a su tope; "
                f"va el de {publico} por peso.{ejemplo}")
    return f"🎯 Motivo: en los últimos {leidos} mensajes hablan de {publico}: {frases}.{ejemplo}"


@contextlib.contextmanager
def abrir_bot_whatsapp():
    """Abre WhatsApp esperando a que la escucha de Hipertex suelte el perfil.

    La escucha cierra su navegador en cuanto ve `wa_pausa`; si el publicador se
    conecta por CDP justo en ese momento, Playwright recibe "browser has been
    closed". Se reintenta una vez con el perfil ya libre.
    """
    from whatsapp_bot import BotWhatsApp, ErrorWhatsApp

    # Cuentas de ChambaTex publican ocultas, sin ventana (pedido de Percy 21-12-2026).
    # Para verla: CHAMBATEX_WA_VISIBLE=1.
    oculto = bool(os.environ.get("CHAMBATEX_WA_PROFILE")) and os.environ.get("CHAMBATEX_WA_VISIBLE") != "1"
    ultimo: ErrorWhatsApp | None = None
    for intento in (1, 2):
        bot = BotWhatsApp(headless=oculto)
        try:
            bot.__enter__()
            bot.abrir()
        except ErrorWhatsApp as exc:
            ultimo = exc
            try:
                bot.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
            if intento == 1:
                print(f"\n  [aviso] WhatsApp no abrió ({exc}); espero 15 s y reintento...")
                time.sleep(15)
                continue
            raise
        try:
            yield bot
        finally:
            bot.__exit__(None, None, None)
        return
    if ultimo is not None:
        raise ultimo


def publicar_whatsapp_por_contexto(plan: list[dict], cfg: dict, videos: list[dict],
                                   pesos_wa: dict, estado: dict, tope: int,
                                   forzado: str | None, mensajes_fallback: str,
                                   captura_telegram, temas: dict | None = None) -> list[dict]:
    """Envía a cada grupo de WhatsApp el video del tema fijado o de sus mensajes recientes.

    Reutiliza el mismo bot y el mismo registro que `whatsapp_publicar.publicar`, pero
    abre el grupo primero para leer su contexto y elegir el video antes de enviar.
    """
    import carteles_azar
    import plantillas
    import publicar
    import whatsapp_estado
    import whatsapp_publicar

    ritmo = cfg.get("whatsapp_grupos", {})
    # ~20 mensajes recientes: cada uno puede indicar su propio tema (busca, compra, venta, taller...).
    limite = min(int(ritmo.get("mensajes_por_grupo", 80)), 25)
    scrolls = min(int(ritmo.get("scrolls", 8)), 1)
    resultados: list[dict] = []
    temas = temas or {}
    ids = {v["id"] for v in videos if v["id"] in pesos_wa}

    with pedir_whatsapp_a_la_escucha(), abrir_bot_whatsapp() as bot:
        # Grupos que no se encontraron (WhatsApp aún sincronizando, nombres con espacios raros):
        # se reintentan UNA vez al final de la tanda. Los «no se pudo enviar» no, para no duplicar.
        cola = list(plan)
        reintentados: set[str] = set()
        for i, item in enumerate(cola, 1):
            # /pausar desde Telegram también corta una tanda que ya está corriendo.
            try:
                from publicar import cargar_config as _cfg
                if (_cfg().get("pausa_publicaciones") or {}).get("activa"):
                    print("")
                    print(f"  ⏸ Pausado desde Telegram: me detengo antes del grupo {i}/{len(cola)}.")
                    break
            except Exception:  # noqa: BLE001
                pass

            print("")
            print(f"  [{i}/{len(cola)}] {item['grupo']}")
            grupo = _grupo_de_item(item)
            camp = None
            video_id = None
            por_que = ""
            texto = ""
            ok = False
            detalle = ""
            try:
                bot.abrir_grupo(grupo)
                tema_fijado = _tema_fijado(item, temas, ids)
                textos = []
                if tema_fijado:
                    tema = tema_fijado
                else:
                    try:
                        mensajes = bot.leer_mensajes(limite=limite, scrolls=scrolls)
                        textos = [getattr(m, "texto", "") for m in mensajes]
                    except Exception as exc:  # noqa: BLE001
                        print(f"      [aviso] no se pudo leer el contexto del grupo: {exc}")
                    tema = video_por_tema(textos, videos)
                if forzado:
                    video_id = forzado
                elif tema_fijado:
                    video_id = elegir_video(pesos_wa, estado, "whatsapp", tope=tope, tema_video=tema_fijado)
                else:
                    hay_contexto = any(str(t).strip() for t in textos)
                    fuente = textos if hay_contexto else ([mensajes_fallback] if mensajes_fallback else [])
                    video_id = elegir_video_para_textos(
                        fuente, pesos_wa, estado, "whatsapp", tope=tope, videos=videos,
                    )
                video = next((v for v in videos if v["id"] == video_id), videos[0])
                camp = armar_campana(video)
                whatsapp_estado._TIPOS_CACHE[camp["id"]] = publicar.tipo_publico(camp)
                texto = plantillas.texto_para_grupo(camp, item["grupo"])
                imagenes = carteles_azar.vigentes(whatsapp_publicar.adjuntos_whatsapp(camp), camp)

                motivo = f"tema del grupo: {tema}" if tema else "sin tema: presentación general"
                print(f"      video: {video_id} ({motivo})")
                if tema_fijado:
                    por_que = f"📌 Motivo: tema fijado en el monitor ({tema_fijado})."
                    if forzado:
                        por_que += f" {motivo_eleccion(video_id, textos, videos, forzado)}"
                    elif video_id != tema_fijado:
                        por_que += f" Llegó a su tope; se eligió {video_id} por peso."
                else:
                    por_que = motivo_eleccion(video_id, textos, videos, forzado)
                print(f"      {por_que.splitlines()[0]}")

                if bot.enviar(texto, imagenes):
                    pendiente = bot._esperar_envio_completo()
                    ok = not pendiente
                    detalle = "publicado" if ok else pendiente
                else:
                    try:
                        bot.diagnostico("enviar")
                    except Exception:  # noqa: BLE001
                        pass
                    detalle = "no se pudo enviar el mensaje"
            except Exception as exc:  # noqa: BLE001 - un grupo caído no corta la tanda
                detalle = str(exc)

            camp_id = camp["id"] if camp else item["campana"]["id"]
            whatsapp_estado.registrar(camp_id, item["clave"], ok, detalle, item["codigo"])
            print(f"      {'OK   ' if ok else 'FALLA'} {item['grupo']}: {detalle}")
            if ok:
                registrar_publicacion(estado, video_id=video_id, red="whatsapp")
                try:
                    captura_telegram.avisar_publicado(
                        bot.page, "whatsapp", item["grupo"], camp_id, detalle, texto=texto,
                        motivo=por_que,
                    )
                except Exception:  # noqa: BLE001
                    pass
            resultados.append({"grupo": item["grupo"], "video": video_id, "ok": ok, "detalle": detalle})
            if (not ok and item["clave"] not in reintentados
                    and ("no se encontró" in detalle or "no cargó" in detalle)):
                reintentados.add(item["clave"])
                cola.append(item)
                print("      (lo vuelvo a intentar al final de la tanda)")

            if i < len(cola):
                whatsapp_publicar.esperar(ritmo.get("delay_min_seg", 180), ritmo.get("delay_max_seg", 300))

    return resultados


def publicar_facebook_por_contexto(plan: list[dict], cfg: dict, videos: list[dict],
                                   pesos_fb: dict, estado: dict, tope: int,
                                   forzado: str | None, captura_telegram) -> list[dict]:
    """Publica en cada grupo de Facebook el video del tema de sus últimas publicaciones.

    Imprime OK/FALLA por grupo (el monitor lee esas líneas) y solo registra lo que salió.
    """
    import fb_verificacion
    import publicar  # noqa: E402
    import plantillas  # noqa: E402
    import whatsapp_publicar
    from facebook_bot import BotFacebook, ErrorFacebook, ErrorSesionFacebook

    grupos = publicar.cargar_grupos(cfg)
    por_nombre = {g["nombre"]: g for g in grupos}
    ritmo = cfg.get("ritmo", {})
    resultados: list[dict] = []

    try:
        # Oculto, sin ventana (pedido de Percy 28-12-2026). Para verla: CHAMBATEX_FB_VISIBLE=1.
        oculto = os.environ.get("CHAMBATEX_FB_VISIBLE") != "1"
        with BotFacebook(headless=oculto) as bot:
            bot.abrir(espera_login=20 if oculto else 600)  # sin ventana nadie puede entrar: avisa y termina

            for i, item in enumerate(plan, 1):
                if (publicar.cargar_config().get("pausa_publicaciones") or {}).get("activa"):
                    print(f"\n  ⏸ Pausado desde Telegram: me detengo antes del grupo {i}/{len(plan)}.")
                    break
                grupo = item["grupo"]
                url = item.get("url") or (por_nombre.get(grupo, {}) or {}).get("url", "")

                # Leer últimas publicaciones del grupo (máx. 5)
                publicaciones = []
                if url:
                    try:
                        bot.page.goto(url, wait_until="domcontentloaded")
                        # Sin esperar a que pinte, no hay tema y todos caen en la presentación general.
                        bot.page.wait_for_selector('div[role="article"]', timeout=15000)
                        bot.page.mouse.wheel(0, 1500)
                        bot.page.wait_for_timeout(2500)
                        publicaciones = bot.leer_publicaciones(limite=5) or []
                    except Exception as exc:
                        print(f"      [aviso] no se pudo leer publicaciones del grupo: {exc}")

                textos = [str(p) for p in publicaciones if str(p).strip()]

                tema = None
                if forzado:
                    video_id = forzado
                elif textos:
                    tema = video_por_tema(textos, videos)
                    if tema:
                        video_id = elegir_video(pesos_fb, estado, "facebook", tope=tope, tema_video=tema)
                    else:
                        video_id = elegir_video(pesos_fb, estado, "facebook", tope=tope)
                else:
                    video_id = elegir_video(pesos_fb, estado, "facebook", tope=tope)

                # Si el video elegido llegó al tope, probar con otro con cupo
                if not puedo_publicar(estado, video_id=video_id, red="facebook", tope=tope):
                    video_id = elegir_video(pesos_fb, estado, "facebook", tope=tope)

                video = next((v for v in videos if v["id"] == video_id), videos[0])
                camp = armar_campana(video, "facebook")
                camp["video_id"] = video_id
                item["campana"] = camp
                item["texto"] = plantillas.texto_para_grupo(camp, item["grupo"]).replace("*", "")
                item["imagenes"] = publicar.imagenes_de(camp)

                motivo = f"tema del grupo: {tema}" if tema else "sin tema: presentación general"
                print(f"\n  [{i}/{len(plan)}] {grupo}\n      video: {video_id} ({motivo})")

                try:
                    res = bot.publicar_en_grupo(url, item["texto"], item["imagenes"])
                    ok, detalle = res.ok, res.detalle
                except Exception as exc:  # noqa: BLE001 - un grupo caído no corta la tanda
                    ok, detalle = False, str(exc)
                print(f"      {'OK   ' if ok else 'FALLA'} {grupo}: {detalle}")
                resultados.append({"grupo": grupo, "video": video_id, "ok": ok, "detalle": detalle})
                if ok:
                    registrar_publicacion(estado, video_id=video_id, red="facebook")
                    try:
                        captura_telegram.avisar_publicado(
                            bot.page, "facebook", grupo, camp["id"], detalle, texto=item["texto"],
                            motivo=motivo_eleccion(video_id, textos, videos, forzado),
                        )
                    except Exception:  # noqa: BLE001
                        pass

                bloqueo = bot.bloqueo_actual()
                if bloqueo:
                    print(f"\n  [error] Facebook pide {bloqueo}: detengo la tanda.")
                    fb_verificacion.avisar(bot.page, bloqueo, "Detuve la publicidad de ChambaTex.")
                    break
                if i < len(plan):
                    whatsapp_publicar.esperar(ritmo.get("delay_min_seg", 180), ritmo.get("delay_max_seg", 360))

    except ErrorSesionFacebook as exc:
        print(f"\n  [error] {exc}")
        raise
    except ErrorFacebook as exc:
        print(f"\n  [error] {exc}")
        raise
    return resultados


def usar_sesion_monitor(redes: list[str], exigir: bool = True) -> None:
    """Pasa a los bots la sesión que manda el monitor (MONITOR_* -> CHAMBATEX_*).

    Va antes de importar los bots, que leen estas variables al cargarse. Si falta un dato
    se detiene: nunca se abre un perfil propio en lugar del de la cuenta del monitor.
    """
    requeridas = {"facebook": ("FB_PROFILE", "FB_CDP", "FB_ACTOR_ID"), "whatsapp": ("WA_PROFILE", "WA_CDP")}
    opcionales = {"facebook": ("FB_PROFILE_DIR", "FB_ACTOR_NOMBRE"), "whatsapp": ()}
    faltan = []
    for red in redes:
        for nombre in requeridas[red] + opcionales[red]:
            valor = os.environ.get(f"MONITOR_{nombre}", "").strip()
            if valor:
                os.environ[f"CHAMBATEX_{nombre}"] = valor
            else:
                os.environ.pop(f"CHAMBATEX_{nombre}", None)
                if nombre in requeridas[red]:
                    faltan.append(f"MONITOR_{nombre}")
    if faltan and exigir:
        raise RuntimeError("el monitor no envió la sesión de la cuenta (falta "
                           f"{', '.join(faltan)}). Publica desde el monitor.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Lanza la publicidad de ChambaTex.")
    parser.add_argument("--redes", nargs="*", default=["facebook", "whatsapp"], help="facebook whatsapp")
    parser.add_argument("--simular", action="store_true", help="Muestra el plan y no publica.")
    parser.add_argument("--tope", type=int, default=3, help="Máximo de veces por video y red.")
    parser.add_argument("--video", default=None, help="Forzar un video (clientes, maquinista, personal, maquinas_compra, maquinas_venta, presentacion).")
    parser.add_argument("--mensajes", default="", help="Últimos mensajes de un grupo para elegir por tema.")
    parser.add_argument("--grupos", nargs="*", default=None, help="Solo estos grupos de WhatsApp (nombre exacto o clave).")
    parser.add_argument("--grupos-fb", nargs="+", help="Solo estos grupos de Facebook (ID, slug o URL).")
    parser.add_argument("--temas", type=Path, help="Archivo JSON con temas de WhatsApp por nombre o clave de grupo.")
    args = parser.parse_args()

    redes = [r for r in args.redes if r in REDES_VALIDAS]
    ignoradas = [r for r in args.redes if r not in REDES_VALIDAS]
    if ignoradas:
        print(f"[aviso] Redes sin publicador todavía: {', '.join(ignoradas)} (solo facebook y whatsapp).")
    if not redes:
        print("No hay redes válidas para publicar.")
        return 1

    temas = {}
    if args.temas and "whatsapp" in redes:
        try:
            args.temas = args.temas.resolve()
            temas = json.loads(args.temas.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            parser.error(f"no se pudo leer --temas: {exc}")
        if not isinstance(temas, dict):
            parser.error("--temas debe contener un diccionario de grupo a tema")

    try:
        usar_sesion_monitor(redes, exigir=not args.simular)
    except RuntimeError as exc:
        print(f"  [error] {exc}")
        return 1

    sys.path.insert(0, str(PUBLICIDAD))
    import captura_telegram  # noqa: E402
    import publicar  # noqa: E402
    import plantillas  # noqa: E402
    import whatsapp_publicar  # noqa: E402
    import whatsapp_estado  # noqa: E402

    cfg = publicar.cargar_config()
    if (cfg.get("pausa_publicaciones") or {}).get("activa") and not args.simular:
        print("Publicaciones en pausa (Telegram /pausar): no se publicó nada.")
        avisar(captura_telegram, "ChambaTex: no lancé la publicidad, las publicaciones están en pausa.")
        return 0

    ocupadas = []
    tomadas = []
    heredadas = set(filter(None, os.environ.get("CHAMBATEX_SIN_CANDADO", "").split(",")))
    for red in redes:
        if red in heredadas:
            continue
        if _tomar_candado(red):
            tomadas.append(red)
        else:
            ocupadas.append(red)
    if ocupadas:
        avisar(captura_telegram, "ChambaTex: ya hay una publicidad en curso en "
                                 f"{', '.join(ocupadas)}; no lancé otra copia.")
        return 0
    for red in tomadas:
        atexit.register(_soltar_candado, red)

    videos = cargar_videos()
    pesos = cargar_pesos()
    estado = cargar_estado()

    # Todos los videos son de la misma campaña base (tipo "servicios" -> "clientes"):
    # así el cupo diario de clientes por grupo se descuenta igual, elija el video que elija.
    for video in videos:
        whatsapp_estado._TIPOS_CACHE[f"chambatex-video-{video['id']}"] = "clientes"

    planes = {"facebook": [], "whatsapp": []}
    if "whatsapp" in redes:
        # La estructura de grupos/topes sale de armar_plan; el video se elige por grupo al enviar.
        base = armar_campana(videos[0])
        with solo_envios_chambatex(whatsapp_estado):
            planes["whatsapp"] = whatsapp_publicar.armar_plan(
                [base], cfg, set(args.grupos) if args.grupos else None)
    if "facebook" in redes:
        planes["facebook"] = armar_plan_fb(publicar, armar_campana(videos[0], "facebook"), cfg, args.grupos_fb)

    piezas = []
    if "whatsapp" in redes:
        piezas.append(f"whatsapp: por grupo ({len(planes['whatsapp'])} grupos)")
    if planes["facebook"]:
        piezas.append(f"facebook: por tema de publicaciones ({len(planes['facebook'])} grupos)")
    detalle = " · ".join(piezas)
    print(f"{datetime.now():%Y-%m-%d %H:%M} · ChambaTex publicidad · {detalle or 'sin grupos'}")

    print("\nWHATSAPP  (cupo propio de ChambaTex, aparte de Hipertex)")
    with solo_envios_chambatex(whatsapp_estado):
        whatsapp_publicar.mostrar_plan(planes["whatsapp"], cfg)
    if planes["whatsapp"]:
        print("  (cada grupo recibe el video de su tema reciente; si no hay tema, se elige por pesos)")
    print("\nFACEBOOK")
    publicar.mostrar_plan(planes["facebook"])

    if args.simular:
        vista_simulada(planes["whatsapp"], videos, pesos["whatsapp"], estado, args.tope,
                       args.video, args.mensajes, temas)
        print("\n(simulación: no se publicó nada)")
        avisar(captura_telegram, f"ChambaTex (simulación): {detalle or 'sin grupos'}")
        return 0

    avisar(captura_telegram, f"ChambaTex: lanzando publicidad · {detalle or 'sin grupos'}")

    # WhatsApp y Facebook son independientes (navegadores y cupos distintos): si hay las
    # dos, WhatsApp va en un proceso hijo y Facebook aquí, a la vez. Playwright sync no se
    # comparte entre hilos, por eso es un proceso y no un hilo.
    hijo = None
    if planes["whatsapp"] and planes["facebook"]:
        hijo = lanzar_whatsapp_en_paralelo(args)
    try:
        if planes["whatsapp"] and hijo is None:
            print("\nWHATSAPP")
            try:
                publicar_whatsapp_por_contexto(
                    planes["whatsapp"], cfg, videos, pesos["whatsapp"], estado, args.tope,
                    args.video, args.mensajes, captura_telegram, temas,
                )
            except Exception as exc:  # noqa: BLE001
                from whatsapp_bot import ErrorWhatsApp

                if not isinstance(exc, ErrorWhatsApp):
                    raise
                print(f"\n  [error] {exc}")
        if planes["facebook"]:
            print("\nFACEBOOK")
            publicar_facebook_por_contexto(
                planes["facebook"], cfg, videos, pesos["facebook"], estado, args.tope,
                args.video, captura_telegram,
            )
        if hijo is not None:
            print("\n  (Facebook terminó; espero a que WhatsApp termine su tanda)")
            hijo.wait()
            hijo = None
    finally:
        # Un servicio = un proceso: si este lanzador se corta, no deja el de WhatsApp suelto.
        if hijo is not None and hijo.poll() is None:
            hijo.terminate()
            try:
                hijo.wait(timeout=15)
            except Exception:  # noqa: BLE001
                hijo.kill()
    avisar(captura_telegram, f"ChambaTex: publicidad terminada · {detalle or 'sin grupos'}")
    return 0


def lanzar_whatsapp_en_paralelo(args):
    """Arranca este mismo script solo para WhatsApp (escribe en el mismo log)."""
    import subprocess

    cmd = [sys.executable, str(Path(__file__).resolve()), "--redes", "whatsapp", "--tope", str(args.tope)]
    if args.video:
        cmd += ["--video", args.video]
    if args.mensajes:
        cmd += ["--mensajes", args.mensajes]
    if args.grupos:
        cmd += ["--grupos", *args.grupos]
    if args.temas:
        cmd += ["--temas", str(args.temas)]
    print("\n  WhatsApp va en paralelo (proceso aparte); aquí sigue Facebook.")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    entorno = dict(os.environ, CHAMBATEX_SIN_CANDADO="whatsapp")
    try:
        return subprocess.Popen(cmd, cwd=str(PROYECTO), creationflags=flags, env=entorno)
    except OSError as exc:
        print(f"  [aviso] no pude abrir WhatsApp en paralelo ({exc}); va después de Facebook.")
        return None


if __name__ == "__main__":
    # Lanzado desde el bot de Telegram, la salida va a un archivo en cp1252 y los emojis
    # de los textos (🧵, 👆…) tumbaban el envío (02-12-2026). Forzar UTF-8 siempre.
    for _flujo in (sys.stdout, sys.stderr):
        try:
            _flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    with LOG.open("a", encoding="utf-8", errors="replace") as log, \
            contextlib.redirect_stdout(Tee(sys.stdout, log)), \
            contextlib.redirect_stderr(Tee(sys.stderr, log)):
        raise SystemExit(main())
