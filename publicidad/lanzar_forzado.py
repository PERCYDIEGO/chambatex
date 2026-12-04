"""Claude 02-12-2026 — Percy: «mándalos en la hora pico, la idea es que usen la web de ChambaTex».

Lanza lanzar_publicidad.py igual que siempre, pero deja entrar a los grupos de WhatsApp
indicados en --forzar aunque hayan recibido la misma campaña de ChambaTex hace menos de
3 días (regla dias_para_repetir_campana). Todo lo demás (pausa, tope diario, 3 h entre
mensajes, un anuncio por tipo y día) se respeta.

No edita lanzar_publicidad.py: lo importa y cambia solo esa consulta mientras corre.
Uso: python publicidad/lanzar_forzado.py --forzar n:cd3e9cd8e716 n:bd04170dc0ea -- --video maquinista --redes whatsapp
"""
import runpy
import sys
from pathlib import Path

RAIZ = Path(r"D:\proyectos\hipertex\hipertex-publicar")
sys.path.insert(0, str(RAIZ))

argv = sys.argv[1:]
forzar = set()
if "--forzar" in argv:
    i = argv.index("--forzar")
    fin = argv.index("--") if "--" in argv else len(argv)
    forzar = set(argv[i + 1:fin])
    argv = argv[:i] + argv[fin + 1:]

import whatsapp_estado  # noqa: E402

_original = whatsapp_estado.dias_desde_campana


def _forzado(grupo):
    return "todos" in forzar or grupo in forzar


def dias_desde_campana(campana, grupo):
    if _forzado(grupo) and str(campana).startswith("chambatex"):
        return None  # se manda igual (decisión de Percy)
    return _original(campana, grupo)


# Percy 02-12-2026 21:55 «manda ahorita» (los 9 grupos ya tenían su anuncio del día): con --forzar todos
# tampoco cuenta el «1 anuncio por tipo y día». Las 3 h entre mensajes y el tope diario siguen.
_original_tipo = whatsapp_estado.envios_hoy_tipo


def envios_hoy_tipo(grupo, tipo):
    return 0 if _forzado(grupo) else _original_tipo(grupo, tipo)


whatsapp_estado.dias_desde_campana = dias_desde_campana
whatsapp_estado.envios_hoy_tipo = envios_hoy_tipo

# Percy 03-12-2026: el botón "Publicar modo dios" lanza este archivo con --forzar todos --sin-topes.
# En ese caso tampoco se cuenta las 3 h entre mensajes del grupo (aunque el grupo ya tuvo su anuncio hoy).
_orig_horas = whatsapp_estado.horas_desde_ultimo


def horas_desde_ultimo(grupo):
    if _forzado(grupo):
        return None
    return _orig_horas(grupo)


# --sin-topes ignora también las 3 h entre mensajes (ahora en una función, para no reinvertir arriba).
# Percy 02-12-2026 22:15 «programa para que salga a las 11 pm» (cupos del día ya llenos, avisado del riesgo):
# --sin-topes ignora también el tope diario y las 3 h entre mensajes, en WhatsApp y en Facebook.
# Solo cambia cómo se ARMA el plan; los envíos se siguen registrando igual. Usar una red por proceso
# (con las dos, WhatsApp va en un proceso hijo que no hereda estos cambios).
if "--sin-topes" in argv:
    argv.remove("--sin-topes")
    import estado as estado_fb  # noqa: E402  (el de Facebook, en hipertex-publicar)

    whatsapp_estado.envios_hoy = lambda *a, **k: 0
    whatsapp_estado.horas_desde_ultimo = horas_desde_ultimo
    estado_fb.envios_hoy = lambda *a, **k: 0
    estado_fb.envios_hoy_grupo = lambda grupo, tipo: 0
    estado_fb.horas_desde_ultimo = lambda grupo: None
    _orig_dias_fb = estado_fb.dias_desde_campana
    estado_fb.dias_desde_campana = lambda campana, grupo: (
        None if str(campana).startswith("chambatex") else _orig_dias_fb(campana, grupo))
# Percy 03-12-2026: «tiene que ser diario: si en un día hay 3 horas pico, las 3 veces se envía por grupo».
# --pico N: cada grupo puede recibir hasta N anuncios de ChambaTex al día (uno por hora pico). Ya no espera
# 3 días para repetir campaña ni cuenta el tope diario global; SÍ se respetan las 3 h entre mensajes del grupo
# (las tareas diarias van separadas 3.5-4 h). Lo usan las tareas «ChambaTex pico …».
if "--pico" in argv:
    i = argv.index("--pico")
    por_dia = int(argv[i + 1])
    del argv[i:i + 2]
    import estado as estado_fb  # noqa: E402

    _wa_tipo, _wa_dias = whatsapp_estado.envios_hoy_tipo, whatsapp_estado.dias_desde_campana
    whatsapp_estado.envios_hoy = lambda *a, **k: 0
    whatsapp_estado.envios_hoy_tipo = lambda grupo, tipo: 0 if _wa_tipo(grupo, tipo) < por_dia else por_dia
    whatsapp_estado.dias_desde_campana = lambda campana, grupo: (
        None if str(campana).startswith("chambatex") else _wa_dias(campana, grupo))
    _fb_grupo, _fb_dias = estado_fb.envios_hoy_grupo, estado_fb.dias_desde_campana
    estado_fb.envios_hoy = lambda *a, **k: 0
    estado_fb.envios_hoy_grupo = lambda grupo, tipo: 0 if _fb_grupo(grupo, tipo) < por_dia else por_dia
    estado_fb.dias_desde_campana = lambda campana, grupo: (
        None if str(campana).startswith("chambatex") else _fb_dias(campana, grupo))
sys.argv = [str(Path(__file__).with_name("lanzar_publicidad.py"))] + argv
runpy.run_path(sys.argv[0], run_name="__main__")
