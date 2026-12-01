"""Reel ChambaTex v4 = imagen del v3 (con 2.ª pasada de tapado: tapar_v4.py) + voz en off peruana + efectos estilo TikTok viral.
Los efectos (ding, whoosh, pop, rayón, boom, ka-ching, riser) se GENERAN con numpy: son propios, sin derechos,
para que FB/IG/TikTok no silencien el anuncio. La música es la pista propia del v3 regenerada a 120 BPM, que baja con la voz.
Uso: python reel4_voz.py <video_tapado.mp4> <salida.mp4> <carpeta_tmp>"""
import asyncio, json, subprocess, sys, wave
from pathlib import Path
import numpy as np
import edge_tts

VIDEO, SALIDA, TMP = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
TMP.mkdir(parents=True, exist_ok=True)
SR, DUR = 44100, 28.0
VOZ = "es-PE-AlexNeural"
rng = np.random.default_rng(11)

# (inicio s, frase, máximo s) — alineado con los carteles del v3.
# «Chamba Tex» separado para que el TTS acentúe bien las dos partes (en pantalla sigue «ChambaTex»).
FRASES = [
    (0.15, "¿Te enteras tarde de los pedidos y las chambas?", 2.25),
    (2.5, "¡Mira esto!", 1.2),
    (4.1, "Pedidos y chambas reales, que se pierden entre mensajes.", 3.6),
    (8.1, "Chamba Tex los reúne en un solo lugar, cada día.", 3.6),
    (12.12, "Clientes que buscan taller, talleres que buscan maquinistas, y máquinas en venta.", 4.25),
    (16.6, "Sin intermediarios: le escribes directo a quien publicó.", 3.7),
    (20.6, "Crea tu ficha gratis, y muestra tu trabajo.", 3.3),
    (24.3, "Búscanos como Chamba Tex, y crea tu ficha gratis.", 3.4),
]
DROPS = [(1.8, 2.0), (23.8, 24.0)]   # silencio de música y efectos antes del golpe (estilo «drop»)

def leer(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)

async def tts(texto, archivo):
    await edge_tts.Communicate(texto, VOZ, rate="+12%", pitch="+2Hz").save(str(archivo))

def voz():
    pista = np.zeros(int(SR * DUR)); mascara = np.zeros_like(pista)
    for i, (t0, frase, maxi) in enumerate(FRASES):
        mp3 = TMP / f"voz{i}.mp3"
        if not mp3.exists(): asyncio.run(tts(frase, mp3))
        x = leer(mp3)
        nz = np.where(np.abs(x) > 0.003)[0]; x = x[max(0, nz[0] - 400): nz[-1] + 2600]   # sin comerse la consonante final
        d = len(x) / SR
        if d > maxi:  # acelera sin cambiar el tono
            out = TMP / f"voz{i}_r.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
                            f"silenceremove=1:0:-55dB,areverse,silenceremove=1:0:-55dB,areverse,atempo={d / maxi:.3f},apad=pad_dur=0.06",
                            "-ar", str(SR), "-ac", "1", str(out)], check=True)
            x = leer(out); d = len(x) / SR
            print(f"  atempo frase {i}: x{(len(x) and d) and (d / maxi):.2f}")
        x = x.copy(); x[:353] *= np.linspace(0, 1, 353); x[-1764:] *= np.linspace(1, 0, 1764)   # sin clics
        print(f"voz {i}: {d:.2f}s (máx {maxi})")
        s = int(t0 * SR); e = min(len(pista), s + len(x))
        pista[s:e] += x[:e - s] / (np.max(np.abs(x)) + 1e-9) * 0.9
        mascara[max(0, s - 2205):e + 4410] = 1
    return pista, mascara

# ---------------- efectos propios ----------------
def env(n, a=0.004, dec=8.0):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t * dec)

def pasa_altos(y, fc):
    a = np.exp(-2 * np.pi * fc / SR); out = np.zeros_like(y); px = py = 0.0
    for i, v in enumerate(y): py = a * (py + v - px); px = v; out[i] = py
    return out

def whoosh(d=0.45):
    n = int(d * SR); r = rng.standard_normal(n); t = np.arange(n) / SR
    corte = 300 + 5000 * (t / d) ** 1.5; y = np.zeros(n); k = 0.0
    for i in range(n):  # pasa-bajos que se abre (barrido)
        a = 1 - np.exp(-2 * np.pi * corte[i] / SR); k += a * (r[i] - k); y[i] = k
    return y * np.sin(np.pi * t / d) ** 2 * 1.8

def pop():
    n = int(0.09 * SR); t = np.arange(n) / SR; f = 1800 * np.exp(-t * 25) + 900
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 45)

def ding():
    n = int(0.9 * SR); t = np.arange(n) / SR
    return sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, .6), (2637, .25), (3951, .1))) * env(n, 0.002, 5)

def boom():  # golpe grave propio, con clic de impacto para que se oiga en el parlante del celular
    n = int(0.7 * SR); t = np.arange(n) / SR; f = 55 + 150 * np.exp(-t * 14)
    y = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 6.0) * 2.5) * 0.9
    m = int(0.015 * SR); y[:m] += np.diff(rng.standard_normal(m + 1)) * env(m, 0.0005, 200) * 0.3
    return pasa_altos(y, 45)

def scratch():  # «rayón de disco» propio: barrido 2 kHz → 400 Hz con ruido
    n = int(0.25 * SR); t = np.arange(n) / SR; f = 2000 * (400 / 2000) ** (t / 0.25)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.6 + 0.4 * rng.standard_normal(n)) * np.sin(np.pi * t / 0.25)

def kaching():
    n = int(0.8 * SR); t = np.arange(n) / SR
    clic = rng.standard_normal(n) * env(n, 0.0005, 120) * 0.6
    campana = sum(np.sin(2 * np.pi * f * t) for f in (2093, 2637, 3136)) / 3 * env(n, 0.002, 6)
    campana[: int(0.06 * SR)] = 0
    return clic + campana

def riser(d=0.95):
    n = int(d * SR); t = np.arange(n) / SR; f = 200 * 2 ** (3 * t / d)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + rng.standard_normal(n) * 0.25) * (t / d) ** 2

# los whoosh tienen su máximo 0.225 s después del inicio → arrancan antes del corte
SFX = [(0.0, ding, .35), (3.70, whoosh, .45), (7.70, whoosh, .45), (11.75, scratch, .3),
       (12.0, pop, .3), (12.5, pop, .3), (13.0, pop, .3), (16.20, whoosh, .45), (20.20, whoosh, .45),
       (20.34, boom, .4), (21.0, kaching, .3), (22.85, riser, .35), (24.0, boom, .45)]

def efectos():
    pista = np.zeros(int(SR * DUR))
    for t0, fn, g in SFX:
        x = fn(); s = int(t0 * SR); e = min(len(pista), s + len(x)); pista[s:e] += x[:e - s] * g
    return pista

def musica():
    """Misma pista propia del v3 (reel3.py) pero a 120 BPM: cada corte (4, 8, 12, 12.5, 13, 16.5, 20.5, 24) cae en un pulso."""
    n = int(SR * DUR); out = np.zeros(n); side = np.ones(n); r = np.random.default_rng(7)
    beat = 60 / 120; nota = lambda m: 440 * 2 ** ((m - 69) / 12)
    acordes = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]; bajos = [45, 41, 36, 43]
    k = 0
    while k * beat < DUR:
        if k * beat > 1.95:
            s = int(k * beat * SR); e = min(n, s + int(.35 * SR)); tt = np.arange(e - s) / SR
            f = 50 + 90 * np.exp(-tt * 30)
            out[s:e] += .9 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
            side[s:e] = np.minimum(side[s:e], 1 - .55 * np.exp(-tt * 8))
            hs = int((k + .5) * beat * SR); he = min(n, hs + int(.05 * SR))
            if hs < n: out[hs:he] += .12 * r.uniform(-1, 1, he - hs) * np.exp(-np.arange(he - hs) / SR * 80)
        k += 1
    mus = np.zeros(n); compas = 4 * beat; c = 0
    while c * compas < DUR:
        ac = acordes[c % 4]; s0 = c * compas
        for i in range(8):
            s = int((s0 + i * beat / 2) * SR); e = min(n, s + int(.4 * SR))
            if s >= n: break
            tt = np.arange(e - s) / SR; m = ac[i % 3] + 12
            mus[s:e] += .08 * np.sign(np.sin(2 * np.pi * nota(m) * tt)) * np.exp(-tt * 7) + .14 * np.sin(2 * np.pi * nota(m) * tt) * np.exp(-tt * 6)
        s = int(s0 * SR); e = min(n, int((s0 + compas) * SR)); tt = np.arange(e - s) / SR
        for m in ac: mus[s:e] += .05 * np.sin(2 * np.pi * nota(m) * tt) * np.minimum(1, tt * 4)
        for i in range(4):
            bs = int((s0 + i * beat) * SR); be = min(n, bs + int(beat * .9 * SR))
            if bs >= n: break
            tb = np.arange(be - bs) / SR; mus[bs:be] += .32 * np.sin(2 * np.pi * nota(bajos[c % 4]) * tb) * np.exp(-tb * 3)
        c += 1
    out += mus * side
    en = np.ones(n); fo = int(2.5 * SR); en[-fo:] = np.linspace(1, 0, fo); en[:2205] = np.linspace(0, 1, 2205)
    out = np.tanh(out * en * 1.1); return out / (np.max(np.abs(out)) * 1.12)

def ganancia_drops():
    g = np.ones(int(SR * DUR)); r = int(0.01 * SR)
    for a, b in DROPS:
        s, e = int(a * SR), int(b * SR); g[s:e] = 0; g[s - r:s] = np.linspace(1, 0, r); g[e:e + r] = np.linspace(0, 1, r)
    return g

def guardar(y, p):
    y = np.clip(y, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype(np.int16).tobytes())

def main():
    v, m = voz()
    # ducking suave: música (a ~30 %) y efectos (a ~50 %) bajan mientras habla la voz
    k = int(0.12 * SR); suave = np.convolve(m, np.ones(k) / k, mode="same")
    mezcla = (musica() * (1 - 0.7 * suave) * 0.8 + efectos() * (1 - 0.5 * suave)) * ganancia_drops() + v
    mezcla *= 0.5
    guardar(mezcla, TMP / "mezcla.wav")
    # loudnorm en dos pasadas → -14 LUFS, pico real <= -1 dBTP
    base = "loudnorm=I=-14:TP=-1.0:LRA=7"
    med = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(TMP / "mezcla.wav"), "-af", base + ":print_format=json",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(med[med.rindex("{"):med.rindex("}") + 1])
    af = (f"{base}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
          f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aformat=channel_layouts=stereo")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(VIDEO), "-i", str(TMP / "mezcla.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", af, "-ar", "44100",
                    "-c:a", "aac", "-b:a", "192k", "-t", str(DUR), "-movflags", "+faststart", str(SALIDA)], check=True)
    print("OK", SALIDA)

main()
