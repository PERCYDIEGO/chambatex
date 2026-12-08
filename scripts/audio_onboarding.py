"""Voz en off y efectos para los videos de onboarding (Percy 29-11-2026: «pon voz y efectos virales, que sea marketero»).
Mismo sonido que el reel v4 (publicidad/videos/generador/reel4_voz.py): voz es-PE-AlexNeural y efectos GENERADOS con
numpy (pop, whoosh, ding, boom, ka-ching, riser) y música propia a 120 BPM: sin derechos de terceros.
Lo usa scripts/video_onboarding_completo.py:
    dur = duracion_voz(texto)            → genera (o reutiliza) la voz y devuelve sus segundos, para esperar a que termine
    mezclar(video, salida, voces, efectos, dur_total)   voces=[(t, texto)], efectos=[(t, 'pop'|'whoosh'|…)]"""
import asyncio
import hashlib
import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np
import edge_tts

SR = 44100
VOZ = "es-PE-AlexNeural"
CACHE = Path(__file__).resolve().parents[1] / "datos" / "videos" / "_voz"
rng = np.random.default_rng(11)


def hablado(texto):
    """El subtítulo dicho en voz alta: sin comillas ni saltos y con la marca bien pronunciada."""
    t = texto.replace("\n", " ").replace("«", "").replace("»", "")
    t = t.replace("www.chambatex.pe", "chamba tex punto pe").replace("chambatex.pe", "chamba tex punto pe")
    # Percy 01-12-2026: «dilo así: CHAMBA..TEX, que se entienda; parece que dices chambetex»: pausa entre las dos palabras
    t = re.sub(r"chamba\s*tex", "Chamba, Tex", t, flags=re.I)  # coma = pausa de ~0,34 s («...» daba 1 s)
    return re.sub(r"\s+", " ", t).strip()


def _archivo(texto):
    return CACHE / (hashlib.md5(f"{VOZ}|{texto}".encode()).hexdigest()[:16] + ".mp3")


def leer(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    nz = np.where(np.abs(x) > 0.003)[0]
    return x[max(0, nz[0] - 400): nz[-1] + 2600] if len(nz) else x  # sin silencios, sin comerse la consonante final


def voz(texto):
    texto = hablado(texto)
    f = _archivo(texto)
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        # en un hilo aparte: Playwright (sync) ya tiene un bucle asyncio corriendo en este
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(1) as hilo:
            hilo.submit(lambda: asyncio.run(edge_tts.Communicate(texto, VOZ, rate="+12%", pitch="+2Hz")
                                            .save(str(f)))).result(timeout=60)
    return leer(f)


def duracion_voz(texto):
    return len(voz(texto)) / SR


# ---------------- efectos propios (copiados del reel v4) ----------------
def env(n, a=0.004, dec=8.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t * dec)


def pasa_altos(y, fc):
    a = np.exp(-2 * np.pi * fc / SR); out = np.zeros_like(y); px = py = 0.0
    for i, v in enumerate(y):
        py = a * (py + v - px); px = v; out[i] = py
    return out


def whoosh(d=0.45):
    n = int(d * SR); r = rng.standard_normal(n); t = np.arange(n) / SR
    corte = 300 + 5000 * (t / d) ** 1.5; y = np.zeros(n); k = 0.0
    for i in range(n):
        a = 1 - np.exp(-2 * np.pi * corte[i] / SR); k += a * (r[i] - k); y[i] = k
    return y * np.sin(np.pi * t / d) ** 2 * 1.8


def pop():
    n = int(0.09 * SR); t = np.arange(n) / SR; f = 1800 * np.exp(-t * 25) + 900
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 45)


def ding():
    n = int(0.9 * SR); t = np.arange(n) / SR
    return sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, .6), (2637, .25), (3951, .1))) * env(n, 0.002, 5)


def boom():
    n = int(0.7 * SR); t = np.arange(n) / SR; f = 55 + 150 * np.exp(-t * 14)
    y = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 6.0) * 2.5) * 0.9
    m = int(0.015 * SR); y[:m] += np.diff(rng.standard_normal(m + 1)) * env(m, 0.0005, 200) * 0.3
    return pasa_altos(y, 45)


def kaching():
    n = int(0.8 * SR); t = np.arange(n) / SR
    clic = rng.standard_normal(n) * env(n, 0.0005, 120) * 0.6
    campana = sum(np.sin(2 * np.pi * f * t) for f in (2093, 2637, 3136)) / 3 * env(n, 0.002, 6)
    campana[: int(0.06 * SR)] = 0
    return clic + campana


def riser(d=0.95):
    n = int(d * SR); t = np.arange(n) / SR; f = 200 * 2 ** (3 * t / d)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + rng.standard_normal(n) * 0.25) * (t / d) ** 2


def tecla():  # clic corto de teclado del celular mientras se escribe
    n = int(0.03 * SR)
    return rng.standard_normal(n) * env(n, 0.0005, 160) * 0.5


EFECTOS = {"pop": (pop, .30), "whoosh": (whoosh, .40), "ding": (ding, .32), "boom": (boom, .45),
           "kaching": (kaching, .35), "riser": (riser, .32), "tecla": (tecla, .10)}
_HECHOS = {}


def musica(dur):
    """Pista propia del v3/v4 a 120 BPM, con bombo que «bombea» la melodía (sidechain)."""
    n = int(SR * dur); out = np.zeros(n); side = np.ones(n); r = np.random.default_rng(7)
    beat = 60 / 120; nota = lambda m: 440 * 2 ** ((m - 69) / 12)
    acordes = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]; bajos = [45, 41, 36, 43]
    k = 0
    while k * beat < dur:
        s = int(k * beat * SR); e = min(n, s + int(.35 * SR)); tt = np.arange(e - s) / SR
        f = 50 + 90 * np.exp(-tt * 30)
        out[s:e] += .9 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
        side[s:e] = np.minimum(side[s:e], 1 - .55 * np.exp(-tt * 8))
        hs = int((k + .5) * beat * SR); he = min(n, hs + int(.05 * SR))
        if hs < n:
            out[hs:he] += .12 * r.uniform(-1, 1, he - hs) * np.exp(-np.arange(he - hs) / SR * 80)
        k += 1
    mus = np.zeros(n); compas = 4 * beat; c = 0
    while c * compas < dur:
        ac = acordes[c % 4]; s0 = c * compas
        for i in range(8):
            s = int((s0 + i * beat / 2) * SR); e = min(n, s + int(.4 * SR))
            if s >= n:
                break
            tt = np.arange(e - s) / SR; m = ac[i % 3] + 12
            mus[s:e] += (.08 * np.sign(np.sin(2 * np.pi * nota(m) * tt)) * np.exp(-tt * 7)
                         + .14 * np.sin(2 * np.pi * nota(m) * tt) * np.exp(-tt * 6))
        s = int(s0 * SR); e = min(n, int((s0 + compas) * SR)); tt = np.arange(e - s) / SR
        for m in ac:
            mus[s:e] += .05 * np.sin(2 * np.pi * nota(m) * tt) * np.minimum(1, tt * 4)
        for i in range(4):
            bs = int((s0 + i * beat) * SR); be = min(n, bs + int(beat * .9 * SR))
            if bs >= n:
                break
            tb = np.arange(be - bs) / SR
            mus[bs:be] += .32 * np.sin(2 * np.pi * nota(bajos[c % 4]) * tb) * np.exp(-tb * 3)
        c += 1
    out += mus * side
    en = np.ones(n); fo = int(2.5 * SR); en[-fo:] = np.linspace(1, 0, fo) ** 2  # bajada curva (council 08-12)
    en[:2205] = np.linspace(0, 1, 2205)
    out = np.tanh(out * en * 1.1)
    return out / (np.max(np.abs(out)) * 1.12)


def _pon(pista, t, x, g=1.0):
    s = int(t * SR)
    if s >= len(pista) or s + len(x) <= 0:
        return
    if s < 0:
        x, s = x[-s:], 0
    e = min(len(pista), s + len(x))
    pista[s:e] += x[:e - s] * g


def guardar(y, p):
    y = np.clip(y, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def mezclar(video, salida, voces, efectos, dur, tmp):
    """Voz (con la música y los efectos bajando mientras habla), loudnorm 2 pasadas a -14 LUFS y mux."""
    n = int(SR * dur)
    pista_voz, mascara, sfx = np.zeros(n), np.zeros(n), np.zeros(n)
    for t, texto in voces:
        x = voz(texto).copy()
        x[:353] *= np.linspace(0, 1, 353); x[-1764:] *= np.linspace(1, 0, 1764)
        _pon(pista_voz, t, x / (np.max(np.abs(x)) + 1e-9) * 0.9)
        s = int(t * SR); mascara[max(0, s - 2205):min(n, s + len(x) + 4410)] = 1
    for t, nombre in efectos:
        fn, g = EFECTOS[nombre]
        if nombre not in _HECHOS or nombre in ("whoosh", "tecla"):  # whoosh y tecla con ruido distinto cada vez
            _HECHOS[nombre] = fn()
        _pon(sfx, t - (0.225 if nombre == "whoosh" else 0), _HECHOS[nombre], g)
    if voces:  # council 08-12-2026: tras la voz del cierre la música no vuelve a subir; solo baja hasta el final
        mascara[int(max(t for t, _ in voces) * SR):] = 1
    k = int(0.12 * SR); suave = np.convolve(mascara, np.ones(k) / k, mode="same")
    mezcla = (musica(dur) * (1 - 0.72 * suave) * 0.55 + sfx * (1 - 0.4 * suave) + pista_voz) * 0.5
    wav = Path(tmp) / (Path(salida).stem + "_mezcla.wav")
    guardar(mezcla, wav)
    base = "loudnorm=I=-14:TP=-1.0:LRA=7"
    med = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", base + ":print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    j = json.loads(med[med.rindex("{"):med.rindex("}") + 1])
    af = (f"{base}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
          f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aformat=channel_layouts=stereo")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", af, "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", str(salida)], check=True)
    return salida
