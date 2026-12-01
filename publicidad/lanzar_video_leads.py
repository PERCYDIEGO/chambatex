"""Lanza el reel de leads de ChambaTex a grupos de WhatsApp y Facebook con el publicador de Hipertex.

Uso:  python lanzar_video_leads.py simular | whatsapp | facebook | todo
Respeta pausa, topes diarios y descansos de cada grupo (armar_plan de hipertex-publicar).
La campaña vive en chambatex/publicidad/campanas_video (no se copia a hipertex-publicar).
"""
import contextlib, json, sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(r"D:\proyectos\hipertex\hipertex-publicar")
CAMP = Path(__file__).resolve().parent / "campanas_video" / (sys.argv[2] if len(sys.argv) > 2 else "chambatex-video-leads.json")  # 28-11: campaña elegible (v4)
LOG = Path(__file__).resolve().parent / "logs" / f"lanzar_video_{datetime.now():%Y%m%d}.log"
LOG.parent.mkdir(exist_ok=True)
modo = sys.argv[1] if len(sys.argv) > 1 else "simular"
if modo not in {"simular", "whatsapp", "facebook", "todo", "forzar_wa", "forzar_fb", "forzar_simular"}:
    raise SystemExit(__doc__)

sys.path.insert(0, str(RAIZ))
import os; os.chdir(RAIZ)
import publicar, whatsapp_publicar, whatsapp_estado, captura_telegram  # noqa: E402


class Tee:
    def __init__(self, *f): self.f = f
    def write(self, t):
        for x in self.f: x.write(t); x.flush()
    def flush(self):
        for x in self.f: x.flush()


with LOG.open("a", encoding="utf-8", errors="replace") as log, \
        contextlib.redirect_stdout(Tee(sys.stdout, log)), contextlib.redirect_stderr(Tee(sys.stderr, log)):
    print(f"\n{datetime.now():%Y-%m-%d %H:%M} · {modo} · reel leads ChambaTex")
    cfg = publicar.cargar_config()
    if (cfg.get("pausa_publicaciones") or {}).get("activa") and modo != "simular":
        print("⏸ Publicaciones en pausa (Telegram /pausar): no se publicó nada."); sys.exit(0)
    camp = json.loads(CAMP.read_text(encoding="utf-8"))
    whatsapp_estado._TIPOS_CACHE[camp["id"]] = publicar.tipo_publico(camp)

    if modo.startswith("forzar"):
        # Percy 27-11 «todo hoy»: sin tope diario; solo se salta el grupo que ya recibió ESTA campaña.
        import whatsapp_bot, plantillas, estado
        pw, pf = [], []
        if modo in {"forzar_wa", "forzar_simular"}:
            grupos = {g.get("nombre"): g for g in whatsapp_publicar.cargar_grupos()}
            for nombre in camp["grupos_whatsapp"]:
                g = grupos.get(nombre)
                if not g:
                    print(f"  [aviso] WhatsApp: no encontré el grupo {nombre}"); continue
                if whatsapp_estado.dias_desde_campana(camp["id"], whatsapp_bot.clave_de(g)) is not None:
                    continue
                pw.append({"campana": camp, "grupo": nombre, "clave": whatsapp_bot.clave_de(g), "id": g.get("id", ""),
                           "codigo": whatsapp_bot.codigo_de(g), "url": g.get("url", ""),
                           "texto": plantillas.texto_para_grupo(camp, nombre),
                           "imagenes": whatsapp_publicar.adjuntos_whatsapp(camp)})
        if modo in {"forzar_fb", "forzar_simular"}:
            urls = {g["nombre"]: g.get("url", "") for g in publicar.cargar_grupos()}
            for nombre in camp["grupos_facebook"]:
                if estado.dias_desde_campana(camp["id"], nombre) is not None:
                    continue
                pf.append({"campana": camp, "publico": publicar.tipo_publico(camp), "grupo": nombre,
                           "url": urls.get(nombre, ""), "texto": plantillas.texto_para_grupo(camp, nombre),
                           "imagenes": publicar.imagenes_de(camp)})
    else:
        pw = whatsapp_publicar.armar_plan([camp], cfg, None) if modo in {"simular", "whatsapp", "todo"} else []
        pf = publicar.armar_plan([camp], cfg, None) if modo in {"simular", "facebook", "todo"} else []
    for x in pf:  # Facebook no usa *negritas* de WhatsApp
        x["texto"] = x["texto"].replace("*", "")
    print("\nWHATSAPP"); whatsapp_publicar.mostrar_plan(pw, cfg)
    print("\nFACEBOOK"); publicar.mostrar_plan(pf)
    if modo in {"simular", "forzar_simular"}:
        print("\n(simulación: no se publicó nada)"); sys.exit(0)
    captura_telegram.enviar_texto(f"ChambaTex: lanzando el video de leads ({len(pw)} WhatsApp, {len(pf)} Facebook). Las capturas llegan aquí.", bot="chambatex")
    if pw:
        print("\nWHATSAPP"); whatsapp_publicar.publicar(pw, cfg, headless=False)
    if pf:
        print("\nFACEBOOK"); publicar.publicar(pf, cfg)
    captura_telegram.enviar_texto("ChambaTex: envío del video de leads terminado.", bot="chambatex")
