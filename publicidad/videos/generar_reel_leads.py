"""Reel ChambaTex v2 (tras council): 25 s, fondo muy desenfocado, tarjetas nítidas con texto real de avisos sin datos,
marca de la web (logo + Bricolage/Instrument), zonas seguras Reels/TikTok, música propia."""
import subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ENTRADA, SALIDA, TMP, FUENTES = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
TMP.mkdir(parents=True, exist_ok=True)
LOGO = Path("D:/proyectos/chambatex/static/icons/icon-512.png")
DOMINIO = sys.argv[5] if len(sys.argv) > 5 else "chambatex.vercel.app"   # temporal: pasar el oficial como 5.º argumento
DUR, VEL = 25.0, 1.4          # 35 s de grabación a 1.4x = 25 s
W, H = 1080, 1920
AZUL, AMBAR, TINTA, BLANCO, GRIS = (46, 61, 143), (240, 179, 74), (27, 30, 41), (255, 255, 255), (180, 184, 196)
PANEL = (17, 19, 25, 222)
def tit(s): return ImageFont.truetype(str(FUENTES / "bricolage800.ttf"), s)
def txt(s, b=False): return ImageFont.truetype(str(FUENTES / ("instrument700.ttf" if b else "instrument600.ttf")), s)

# ---------------- música ----------------
SR = 44100
def musica():
    n = int(SR * DUR); out = np.zeros(n); side = np.ones(n); rng = np.random.default_rng(7)
    beat = 60 / 118
    nota = lambda m: 440 * 2 ** ((m - 69) / 12)
    acordes = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]; bajos = [45, 41, 36, 43]
    k = 0
    while k * beat < DUR:
        if k * beat > 1.9:
            s = int(k * beat * SR); e = min(n, s + int(.35 * SR)); tt = np.arange(e - s) / SR
            f = 50 + 90 * np.exp(-tt * 30)
            out[s:e] += .9 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
            side[s:e] = np.minimum(side[s:e], 1 - .55 * np.exp(-tt * 8))
            hs = int((k + .5) * beat * SR); he = min(n, hs + int(.05 * SR))
            if hs < n: out[hs:he] += .12 * rng.uniform(-1, 1, he - hs) * np.exp(-np.arange(he - hs) / SR * 80)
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
    env = np.ones(n); fo = int(2.5 * SR); env[-fo:] = np.linspace(1, 0, fo); env[:2205] = np.linspace(0, 1, 2205)
    out = np.tanh(out * env * 1.1); out /= np.max(np.abs(out)) * 1.12
    with wave.open(str(TMP / "musica.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())

# ---------------- utilidades de dibujo ----------------
PX0, PX1 = 60, 930          # panel dentro de la zona segura (botones a la derecha desde ~940)
TX = PX0 + 58; ANCHO = PX1 - TX - 44

def envolver(d, texto, f, ancho):
    filas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for pal in parrafo.split():
            prueba = (actual + " " + pal).strip()
            if d.textlength(prueba, font=f) <= ancho: actual = prueba
            else: filas.append(actual); actual = pal
        filas.append(actual)
    return filas

def panel(nombre, bloques, y_centro=860, extra=None):
    """bloques: (texto con \\n manuales, fuente, color, resaltado|None, interlineado)"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    plan = []
    for texto, f, col, res, li in bloques:
        plan.append([(ln, f, col, res, int(f.size * li)) for ln in envolver(d, texto, f, ANCHO)])
    alto = sum(sum(r[4] for r in b) for b in plan) + 34 * (len(plan) - 1)
    y0 = y_centro - alto // 2; top, bot = y0 - 64, y0 + alto + 48
    # panel con barra ámbar recortada por la misma máscara redondeada
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dc = ImageDraw.Draw(capa)
    dc.rectangle((PX0, top, PX1, bot), fill=PANEL); dc.rectangle((PX0, top, PX0 + 14, bot), fill=AMBAR + (255,))
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).rounded_rectangle((PX0, top, PX1, bot), 40, fill=255)
    im.paste(capa, (0, 0), mask); d = ImageDraw.Draw(im)
    y = y0
    for bi, b in enumerate(plan):
        if bi: y += 34
        for ln, f, col, res, h in b:
            asc = f.getmetrics()[0]
            if res:
                tw = d.textlength(ln, font=f)
                d.rounded_rectangle((TX - 16, y - 6, TX + tw + 16, y + h + 2), 14, fill=res)
            d.text((TX, y + (h - f.size) // 2 - (asc - f.size) // 1), ln, font=f, fill=col)
            y += h
    im.save(TMP / nombre)

def aviso(nombre, origen, texto, lugar, y=None, x=110, ancho=860, rot=0):
    """Tarjeta nítida con el TEXTO REAL de un aviso captado; sin nombre, sin foto, teléfono tapado."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c = Image.new("RGBA", (ancho, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, ancho - 1, 419), 32, fill=(255, 255, 255, 250))
    d.ellipse((36, 34, 104, 102), fill=(214, 218, 228))
    d.text((126, 34), "Aviso en un grupo", font=txt(34, True), fill=TINTA)
    d.text((126, 76), origen, font=txt(28), fill=(100, 105, 121))
    yy = 134
    for ln in envolver(d, texto, txt(44, True), ancho - 72):
        d.text((36, yy), ln, font=txt(44, True), fill=TINTA); yy += 56
    yy += 10
    d.text((36, yy), lugar, font=txt(32), fill=(79, 85, 101))
    d.rounded_rectangle((36, yy + 54, 330, yy + 104), 25, fill=(231, 234, 246))
    d.text((56, yy + 60), "Tel. 9•• ••• •••", font=txt(30, True), fill=(38, 51, 111))
    c = c.crop((0, 0, ancho, min(420, yy + 130)))
    if rot: c = c.rotate(rot, expand=True, resample=Image.BICUBIC)
    im.paste(c, (x, y), c); im.save(TMP / nombre)

def fijos():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = txt(40, True); t = "Avisos reales · datos ocultos en este video"
    tw = d.textlength(t, font=f); x = (PX0 + PX1 - tw) / 2
    d.rounded_rectangle((x - 28, 262, x + tw + 28, 330), 34, fill=(17, 19, 25, 215))
    d.text((x, 270), t, font=f, fill=(236, 234, 228))
    f2 = tit(52); t2 = DOMINIO; tw2 = d.textlength(t2, font=f2); x2 = (PX0 + PX1 - tw2) / 2
    d.rounded_rectangle((x2 - 34, 1430, x2 + tw2 + 34, 1522), 46, fill=AZUL + (240,))
    d.text((x2, 1440), t2, font=f2, fill=BLANCO)
    im.save(TMP / "fijos.png")

def final():
    im = Image.new("RGBA", (W, H), AZUL + (255,)); d = ImageDraw.Draw(im)
    # costura punteada decorativa (motivo del logo)
    for yy in (230, 1580):
        for xx in range(40, W - 40, 44): d.rounded_rectangle((xx, yy, xx + 24, yy + 8), 4, fill=(90, 104, 172, 255))
    logo = Image.open(LOGO).convert("RGBA").resize((220, 220), Image.LANCZOS)
    m = Image.new("L", (220, 220), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 219, 219), 62, fill=255)
    d.rounded_rectangle(((W - 260) // 2, 350, (W + 260) // 2, 610), 72, fill=(78, 92, 166, 255))
    im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    im.paste(logo, ((W - 220) // 2, 370), m)
    def c(t, f, y, col):
        d.text(((W - d.textlength(t, font=f)) / 2, y), t, font=f, fill=col)
    c("ChambaTex", tit(124), 620, BLANCO)
    c("El directorio textil del Perú", txt(48), 790, (214, 220, 245))
    c("Crea tu ficha gratis", tit(80), 930, BLANCO)
    f = tit(64); t = DOMINIO; tw = d.textlength(t, font=f)
    d.rounded_rectangle(((W - tw) / 2 - 50, 1080, (W + tw) / 2 + 50, 1210), 65, fill=AMBAR)
    d.text(((W - tw) / 2, 1108), t, font=f, fill=TINTA)
    c("o búscanos como ChambaTex", txt(46, True), 1260, (214, 220, 245))
    im.save(TMP / "final.png")

def carteles():
    G, M, S = tit(88), tit(76), txt(50, True); L = txt(46, True)
    panel("p1.png", [("¿Te enteras tarde\nde los pedidos?", G, BLANCO, None, 1.08),
                     ("Otro taller ya lo agarró.", S, AMBAR, None, 1.3)], y_centro=640)
    aviso("a1.png", "Grupo de costura · hace 1 h", "Se necesita costurero para Gamarra", "Gamarra, La Victoria", y=900, rot=2)
    panel("p2.png", [("Cada día salen\npedidos y chambas", M, BLANCO, None, 1.08),
                     ("en grupos y redes…\ny se pierden entre mensajes", S, GRIS, None, 1.3)], y_centro=600)
    aviso("a2.png", "Grupo de talleres · hace 33 min", "Necesito remallador(a) para cerrado de polos básicos de niños",
          "San Juan de Lurigancho", y=880, rot=-2)
    panel("p3.png", [("ChambaTex\nlos reúne", G, BLANCO, None, 1.08),
                     ("en un solo lugar,\nactualizado cada día", S, GRIS, None, 1.3)])
    lista = [("Clientes que buscan taller", L, BLANCO, None, 1.5), ("Talleres que buscan maquinistas", L, BLANCO, None, 1.5),
             ("Máquinas en venta", L, BLANCO, None, 1.5)]
    for i in range(3):  # entrada escalonada; los no visibles se dibujan transparentes para no mover el layout
        b = [("Encuentras", M, AMBAR, None, 1.15)] + [(f"•  {t}", f, col if j <= i else PANEL, r, li)
                                                     for j, (t, f, col, r, li) in enumerate(lista)]
        panel(f"p4{i}.png", b)
    panel("p5.png", [("Sin intermediarios", M, AMBAR, None, 1.1),
                     ("Le escribes directo\na quien publicó.", tit(66), BLANCO, None, 1.12),
                     ("Nosotros solo te conectamos.", S, GRIS, None, 1.3)])
    panel("p6.png", [("Crea tu ficha", G, BLANCO, None, 1.08), ("GRATIS", tit(140), TINTA, AMBAR + (255,), 1.05),
                     ("y que los clientes\nte encuentren", S, GRIS, None, 1.3)])
    fijos(); final()

# (archivo, inicio, fin)
CAPAS = [("p1.png", 0.0, 3.6), ("a1.png", 0.0, 3.6), ("p2.png", 3.6, 7.6), ("a2.png", 3.6, 7.6), ("p3.png", 7.6, 11.0),
         ("p40.png", 11.0, 11.5), ("p41.png", 11.5, 12.0), ("p42.png", 12.0, 15.0), ("p5.png", 15.0, 18.6),
         ("p6.png", 18.6, 21.2), ("fijos.png", 0.0, 21.2), ("final.png", 21.2, DUR)]
SIN_FUNDIDO_ENTRADA = {"p41.png", "p42.png"}
SIN_FUNDIDO_SALIDA = {"p40.png", "p41.png"}

def montar():
    a = ["ffmpeg", "-v", "error", "-y", "-i", str(ENTRADA), "-i", str(TMP / "musica.wav")]
    for n, _, _ in CAPAS: a += ["-loop", "1", "-framerate", "30", "-t", str(DUR), "-i", str(TMP / n)]
    fc = [f"[0:v]setpts=PTS/{VEL},crop=390:740:0:48,scale=1080:-2,crop=1080:1920,fps=30,tmix=frames=5,"
          "gblur=sigma=48,eq=brightness=-0.16:saturation=0.8,format=yuv420p[v0]"]
    last = "v0"
    for i, (n, s, e) in enumerate(CAPAS):
        fi = "" if n in SIN_FUNDIDO_ENTRADA or s == 0 and n != "fijos.png" and False else f",fade=t=in:st={s}:d=0.3:alpha=1"
        if n in SIN_FUNDIDO_ENTRADA: fi = ""
        fo = "" if (e >= DUR or n in SIN_FUNDIDO_SALIDA) else f",fade=t=out:st={e - 0.3}:d=0.3:alpha=1"
        fc.append(f"[{i + 2}:v]format=rgba{fi}{fo}[c{i}]")
        fc.append(f"[{last}][c{i}]overlay=0:0:enable='between(t,{s},{e})'[v{i + 1}]"); last = f"v{i + 1}"
    fc.append("[1:a]volume=1.0,aformat=channel_layouts=stereo[a]")
    a += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "[a]", "-t", str(DUR), "-c:v", "libx264",
          "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k",
          "-movflags", "+faststart", str(SALIDA)]
    subprocess.run(a, check=True)

musica(); carteles(); montar(); print("OK", SALIDA)
