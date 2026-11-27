"""Versión PUBLICIDAD de los videos de onboarding (Percy 26-11-2026: «con audio viral para la publicidad»).
    python scripts\\videos_publicidad.py [taller|cliente|maquinista ...]
Parte de datos/videos/chambatex_<perfil>.mp4 y de los tiempos en datos/videos/_tmp/<perfil>.json que deja
videos_onboarding.py. Agrega:
  - voz en off con gancho de anuncio (edge-tts, voz peruana), en el momento de cada subtítulo;
  - pista musical ORIGINAL generada aquí (dembow/reggaetón a 96 BPM, Lam-Fa-Do-Sol): sin derechos de autor, así
    Facebook/Instagram/TikTok no silencian ni bloquean el anuncio. La música baja sola cuando habla la voz.
Salida: datos/videos/chambatex_<perfil>_publicidad.mp4 (el original queda igual).
Requiere el Python del sistema (numpy + edge-tts) y ffmpeg."""
import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import numpy as np

R = Path(__file__).resolve().parents[1]
V = R / "datos" / "videos"
TMP = V / "_tmp" / "publicidad"
INTRO, OUTRO = 3.0, 4.0  # portada y cierre de videos_onboarding.py
SR = 44100
BPM = 96
VOZ = "es-PE-AlexNeural"

GUION = {
    "taller": {
        "intro": "¿Tu taller necesita pedidos? Mira.",
        "pasos": [
            "Entra a chambatex punto vercel punto app. Una guía te lleva paso a paso.",
            "Arriba, en Entrar, creas tu cuenta. Gratis.",
            "Solo tu celular y una contraseña. Nada más.",
            "Elige: tengo un taller. Y pon el nombre de tu taller.",
            "¡Listo! Tu ficha ya está creada. Ponle tu zona y una foto.",
            "Pedidos reales: prenda, cantidad y zona.",
            "Escríbeles directo. Un pedido por semana, gratis.",
        ],
        "outro": "ChambaTex. Crea tu cuenta gratis, hoy.",
    },
    "cliente": {
        "intro": "¿Marca, o buscas taller? Mira.",
        "pasos": [
            "Entra a chambatex punto vercel punto app. Una guía te lleva paso a paso.",
            "Arriba, en Entrar, creas tu cuenta. Gratis.",
            "Solo tu celular y una contraseña. Nada más.",
            "Elige: busco taller para mi ropa. O, soy una marca.",
            "Confirmas tu celular una sola vez, por WhatsApp.",
            "Y publicas tu pedido gratis: qué prenda, cuántas y dónde.",
            "¡Listo! Los talleres ven tu pedido y te escriben.",
            "O búscalos tú: talleres reales, con zona y fotos.",
            "Entras a la ficha y le escribes por WhatsApp. Al toque.",
        ],
        "outro": "ChambaTex. Publica tu pedido gratis, hoy.",
    },
    "maquinista": {
        "intro": "¿Maquinista? ¿Buscas chamba? Mira.",
        "pasos": [
            "Entra a chambatex punto vercel punto app. Una guía te lleva paso a paso.",
            "Arriba, en Entrar, creas tu cuenta. Gratis.",
            "Solo tu celular y una contraseña. Nada más.",
            "Elige: soy maquinista, muestrista u otro oficio. Y pon tu nombre.",
            "Estos talleres están buscando personal. Ahorita.",
            "Mira qué buscan, en qué zona, y postula por WhatsApp.",
            "Completa tu perfil y los talleres te encuentran a ti.",
        ],
        "outro": "ChambaTex. Crea tu cuenta gratis, hoy.",
    },
}


# ---------------------------------------------------------------- utilidades
def ff(*args):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])


def duracion(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(f)], capture_output=True, text=True).stdout)


def guardar_wav(archivo, estereo):
    x = np.clip(estereo, -1, 1)
    datos = (x * 32767).astype("<i2")
    with wave.open(str(archivo), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(datos.tobytes())


# ---------------------------------------------------------------- música original
def nota(n):  # número MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, ataque=0.003, caida=0.25):
    t = np.arange(n) / SR
    e = np.exp(-t / caida)
    a = int(ataque * SR)
    if a:
        e[:a] *= np.linspace(0, 1, a)
    return e


def bombo(n):
    t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.18) * 1.0


def caja(n, rng):
    t = np.arange(n) / SR
    ruido = rng.standard_normal(n)
    ruido = ruido - np.concatenate([[0], ruido[:-1]]) * 0.6  # más brillante
    cuerpo = np.sin(2 * np.pi * 190 * t) * env(n, 0.001, 0.05)
    return (ruido * env(n, 0.001, 0.07) * 0.45 + cuerpo * 0.5) * 0.8


def platillo(n, rng, abierto=False):
    r = rng.standard_normal(n)
    r = r - np.concatenate([[0], r[:-1]])  # pasa-altos simple
    return r * env(n, 0.001, 0.09 if abierto else 0.025) * 0.18


def bajo(n, f):
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    e = np.minimum(1, t / 0.005) * np.exp(-t / 0.35)
    return s * e * 0.55


def pluck(n, f):
    t = np.arange(n) / SR
    s = sum(np.sign(np.sin(2 * np.pi * f * k * t)) / k for k in (1, 2)) * 0.5  # cuadrada suave
    s += np.sin(2 * np.pi * f * 2 * t) * 0.3
    return s * env(n, 0.004, 0.16) * 0.12


def musica(segundos, semilla=7):
    """Beat dembow original. 16 pasos por compás; acordes Lam-Fa-Do-Sol (un compás cada uno)."""
    rng = np.random.default_rng(semilla)
    paso = 60 / BPM / 4
    total = int((segundos + 1) * SR)
    L = np.zeros(total)
    Rr = np.zeros(total)
    acordes = [(57, [69, 72, 76]), (53, [65, 69, 72]), (48, [64, 67, 72]), (55, [67, 71, 74])]
    melodia = [76, None, 72, None, 74, 76, None, 72, 69, None, 72, None, 74, None, 72, None]
    n_pasos = int(segundos / paso) + 1
    # intro de 2 compases solo con acordes y platillos, luego entra todo (el "drop")
    for i in range(n_pasos):
        ini = int(i * paso * SR)
        compas, p = divmod(i, 16)
        raiz, triada = acordes[compas % 4]
        lleno = compas >= 2

        def suma(señal, pan=0.0, vol=1.0):
            fin = min(total, ini + len(señal))
            s = señal[: fin - ini] * vol
            L[ini:fin] += s * (1 - max(0, pan))
            Rr[ini:fin] += s * (1 + min(0, pan))

        if lleno and p in (0, 4, 8, 12):
            suma(bombo(int(0.35 * SR)))
        if lleno and p in (3, 6, 11, 14):  # el patrón dembow
            suma(caja(int(0.2 * SR), rng), vol=0.9)
        if p % 2 == 0:
            suma(platillo(int(0.1 * SR), rng), pan=0.3, vol=1.0 if lleno else 0.6)
        if lleno and p in (7, 15):
            suma(platillo(int(0.25 * SR), rng, abierto=True), pan=-0.3)
        if lleno and p in (0, 3, 6, 8, 11, 14):
            suma(bajo(int(paso * 2.6 * SR), nota(raiz - 12)), vol=0.9)
        if p in (0, 6, 10):  # acordes rítmicos
            for k in triada:
                suma(pluck(int(0.4 * SR), nota(k)), pan=-0.2)
        if lleno and compas % 2 == 1 and melodia[p]:
            suma(pluck(int(0.3 * SR), nota(melodia[p] + 12)) * 0.8, pan=0.25)
    # "whoosh" de subida antes del drop
    drop = int(2 * 16 * paso * SR)
    sub = int(1.2 * SR)
    ruido = rng.standard_normal(sub) * np.linspace(0, 0.35, sub) ** 2
    L[drop - sub:drop] += ruido
    Rr[drop - sub:drop] += ruido
    m = np.stack([L, Rr], axis=1)[: int(segundos * SR)]
    m /= np.max(np.abs(m)) + 1e-9
    # fundido final 1.5 s
    f = int(1.5 * SR)
    m[-f:] *= np.linspace(1, 0, f)[:, None]
    return m * 0.9


# ---------------------------------------------------------------- voz
async def hablar(texto, archivo):
    await edge_tts.Communicate(texto, VOZ, rate="+12%", pitch="+2Hz").save(str(archivo))


def pista_voz(perfil, total):
    subs = json.loads((V / "_tmp" / f"{perfil}.json").read_text(encoding="utf-8"))
    g = GUION[perfil]
    assert len(g["pasos"]) == len(subs), f"{perfil}: {len(subs)} subtítulos y {len(g['pasos'])} frases"
    base = subs[0][0] - 0.3  # el cuerpo empieza 0.3 s antes del primer subtítulo (videos_onboarding.armar)
    tramos = [("intro", g["intro"], 0.15, INTRO - 0.1)]
    for i, ((a, b, _), frase) in enumerate(zip(subs, g["pasos"])):
        tramos.append((f"p{i}", frase, INTRO + (a - base) + 0.15, b - a - 0.2))
    tramos.append(("outro", g["outro"], total - OUTRO + 0.3, OUTRO - 0.5))
    entradas, filtros = [], []
    for k, (nombre, frase, inicio, hueco) in enumerate(tramos):
        mp3 = TMP / f"{perfil}_{nombre}.mp3"
        asyncio.run(hablar(frase, mp3))
        wav = TMP / f"{perfil}_{nombre}.wav"
        ff("-i", str(mp3), "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
           "silenceremove=start_periods=1:start_threshold=-45dB,areverse", str(wav))
        d = duracion(wav)
        tempo = min(1.3, d / max(hueco, 0.5)) if d > hueco else 1.0
        print(f"  {nombre}: {d:.1f} s en hueco de {hueco:.1f} s" + (f"  (acelerada x{tempo:.2f})" if tempo > 1 else ""))
        entradas += ["-i", str(wav)]
        ms = int(inicio * 1000)
        filtros.append(f"[{k}:a]atempo={tempo:.3f},adelay={ms}|{ms},aresample={SR},aformat=channel_layouts=stereo[a{k}]")
    n = len(tramos)
    salida = TMP / f"{perfil}_voz.wav"
    ff(*entradas, "-filter_complex", ";".join(filtros) + ";" + "".join(f"[a{k}]" for k in range(n))
       + f"amix=inputs={n}:normalize=0,apad,atrim=0:{total:.2f}[v]", "-map", "[v]", str(salida))
    return salida


# ---------------------------------------------------------------- montaje
def armar(perfil):
    video = V / f"chambatex_{perfil}.mp4"
    total = duracion(video)
    TMP.mkdir(parents=True, exist_ok=True)
    voz = pista_voz(perfil, total)
    beat = TMP / f"{perfil}_musica.wav"
    guardar_wav(beat, musica(total, semilla=len(perfil)))
    salida = V / f"chambatex_{perfil}_publicidad.mp4"
    # voz al frente con algo de presencia; la música baja cuando hay voz (sidechain) y queda de fondo
    filtro = ("[1:a]highpass=f=90,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,volume=2.2,"
              "asplit=2[voz][llave];"
              "[2:a]volume=0.42[mus];"
              "[mus][llave]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[musb];"
              "[voz][musb]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=44100[a]")  # -14 LUFS: nivel de Reels/TikTok
    ff("-i", str(video), "-i", str(voz), "-i", str(beat), "-filter_complex", filtro,
       "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
       "-t", f"{total:.2f}", "-movflags", "+faststart", str(salida))
    print(perfil, "->", salida, f"({total:.0f} s)")
    return salida


if __name__ == "__main__":
    for p in sys.argv[1:] or list(GUION):
        armar(p)
