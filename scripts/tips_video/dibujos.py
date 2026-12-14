"""Dibujos SVG (viewBox 0 0 900 820) de los tips de costura. Animación (la aplica render.html):
  class="ap"  aparece con un pequeño rebote   data-at = fracción de la escena (0–1) en que entra
  class="dr"  el trazo se dibuja (pathLength=1) data-at, data-d = cuánto dura (fracción)
  class="fd"  aparece suave
Colores de la marca ChambaTex (sin el rojo de Hipertex)."""
import math

AZUL, AZUL_S, CREMA, TINTA, TINTA2 = "#2E3D8F", "#E7EAF6", "#F6F4EF", "#1B1E29", "#646979"
AMBAR, VERDE, ALERTA, TELA, TELA2, METAL, METAL2 = "#E0A82E", "#2F8F5B", "#C2502E", "#E2D6C0", "#CDBE9F", "#B9BECB", "#8D93A3"


def svg(cuerpo):
    return (f'<svg viewBox="0 0 900 820" xmlns="http://www.w3.org/2000/svg" font-family="Instrument Sans, sans-serif">'
            f'{cuerpo}</svg>')


def txt(x, y, s, size=34, color=TINTA, peso=700, anchor="middle", cls="fd", at=0.1):
    return (f'<text class="{cls}" data-at="{at}" x="{x}" y="{y}" font-size="{size}" font-weight="{peso}" fill="{color}" '
            f'text-anchor="{anchor}">{s}</text>')


def marca(x, y, ok=True, at=0.6, r=46):
    """Visto verde o equis de alerta en un círculo."""
    if ok:
        dibujo = f'<path d="M{x-20} {y+2} l14 14 l28 -30" stroke="#fff" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        color = VERDE
    else:
        dibujo = (f'<path d="M{x-16} {y-16} l32 32 M{x+16} {y-16} l-32 32" stroke="#fff" stroke-width="10" '
                  f'stroke-linecap="round"/>')
        color = ALERTA
    return f'<g class="ap" data-at="{at}" style="transform-origin:{x}px {y}px"><circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>{dibujo}</g>'


# --- puntada vista de costado: hilo de arriba (azul) y de bobina (ámbar) ---------------------------------------------

def _puntada(modo, y0=330, alto=120, at=0.12):
    """modo: ok | floja (bucles abajo) | apretada (bobina arriba)."""
    x0, x1, paso = 110, 790, 85
    top, bot = y0, y0 + alto
    cruce = {"ok": y0 + alto / 2, "floja": bot + 6, "apretada": top - 6}[modo]
    # hilo de arriba: corre sobre la tela y baja al cruce
    a = f"M{x0} {top - 8}"
    b = f"M{x0} {bot + 8}"
    for i, x in enumerate(range(x0 + paso // 2, x1, paso)):
        if modo == "floja":  # el hilo de arriba forma bucles debajo de la tela
            a += f" L{x - 14} {top - 8} L{x - 6} {bot + 4} C{x - 40} {bot + 90} {x + 40} {bot + 90} {x + 6} {bot + 4} L{x + 14} {top - 8}"
            b += f" L{x} {bot + 8}"
        elif modo == "apretada":  # la bobina sube y se ve arriba
            a += f" L{x - 10} {top - 8} L{x} {cruce} L{x + 10} {top - 8}"
            b += f" L{x - 12} {bot + 8} L{x - 4} {top - 2} C{x - 26} {top - 46} {x + 26} {top - 46} {x + 4} {top - 2} L{x + 12} {bot + 8}"
        else:
            a += f" L{x - 10} {top - 8} L{x} {cruce} L{x + 10} {top - 8}"
            b += f" L{x - 10} {bot + 8} L{x} {cruce} L{x + 10} {bot + 8}"
    a += f" L{x1} {top - 8}"
    b += f" L{x1} {bot + 8}"
    tela = (f'<rect class="fd" data-at="0.02" x="{x0 - 30}" y="{top}" width="{x1 - x0 + 60}" height="{alto}" rx="18" fill="{TELA}"/>'
            f'<rect class="fd" data-at="0.02" x="{x0 - 30}" y="{top + alto * 0.45}" width="{x1 - x0 + 60}" height="{alto * 0.1}" fill="{TELA2}" opacity=".5"/>')
    hilos = (f'<path class="dr" data-at="{at}" data-d="0.35" pathLength="1" d="{b}" stroke="{AMBAR}" stroke-width="9" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
             f'<path class="dr" data-at="{at + 0.05}" data-d="0.35" pathLength="1" d="{a}" stroke="{AZUL}" stroke-width="9" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    etiquetas = (txt(x0 - 30, top - 40, "ARRIBA", 28, TINTA2, 700, "start", at=0.05)
                 + txt(x0 - 30, bot + (150 if modo == "floja" else 70), "ABAJO", 28, TINTA2, 700, "start", at=0.05))
    return tela + hilos + etiquetas


def leyenda(y=720):
    return (f'<g class="fd" data-at="0.08"><rect x="150" y="{y - 26}" width="36" height="12" rx="6" fill="{AZUL}"/>'
            f'<text x="196" y="{y - 12}" font-size="28" font-weight="600" fill="{TINTA}">Hilo de arriba</text>'
            f'<rect x="490" y="{y - 26}" width="36" height="12" rx="6" fill="{AMBAR}"/>'
            f'<text x="536" y="{y - 12}" font-size="28" font-weight="600" fill="{TINTA}">Hilo de la bobina</text></g>')


def perilla(cx, cy, r=120, signo="+", at=0.3, cero=False):
    marcas = "".join(
        f'<line x1="{cx + (r - 18) * math.cos(math.radians(a))}" y1="{cy + (r - 18) * math.sin(math.radians(a))}" '
        f'x2="{cx + (r - 4) * math.cos(math.radians(a))}" y2="{cy + (r - 4) * math.sin(math.radians(a))}" stroke="{TINTA2}" stroke-width="5" stroke-linecap="round"/>'
        for a in range(-210, 31, 30))
    ang = -210 if cero else -90
    aguja = (f'<line x1="{cx}" y1="{cy}" x2="{cx + (r - 40) * math.cos(math.radians(ang))}" y2="{cy + (r - 40) * math.sin(math.radians(ang))}" '
             f'stroke="{AZUL}" stroke-width="12" stroke-linecap="round"/>')
    cuerpo = (f'<g class="ap" data-at="{at}" style="transform-origin:{cx}px {cy}px"><circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{METAL}" stroke-width="8"/>'
              f'{marcas}{aguja}<circle cx="{cx}" cy="{cy}" r="16" fill="{AZUL}"/>'
              + (f'<text x="{cx}" y="{cy + r - 34}" font-size="34" font-weight="800" fill="{AZUL}" text-anchor="middle">0</text>' if cero else "")
              + '</g>')
    if signo and not cero:
        arco_d = 1 if signo == "+" else 0
        x2 = cx + r + 30 if signo == "+" else cx - r - 30
        flecha = (f'<path class="dr" data-at="{at + 0.15}" data-d="0.2" pathLength="1" d="M{cx - (r + 30) if signo == "+" else cx + r + 30} {cy - 30} '
                  f'A{r + 30} {r + 30} 0 0 {arco_d} {x2} {cy - 30}" stroke="{AZUL}" stroke-width="10" fill="none" stroke-linecap="round"/>'
                  f'<text class="ap" data-at="{at + 0.3}" x="{x2 + (34 if signo == "+" else -34)}" y="{cy + 24}" font-size="80" font-weight="800" fill="{AZUL}" text-anchor="middle" '
                  f'style="transform-origin:{x2}px {cy}px">{"+" if signo == "+" else "−"}</text>')
        cuerpo += flecha
    return cuerpo


# --- piezas -----------------------------------------------------------------------------------------------------------

def aguja_dib(x, y, alto=520, ancho=26, punta="normal", at=0.1, rot=0, ranura=False, cls="ap"):
    """Aguja vertical con su ojo; punta normal | bola | rota."""
    yb = y + alto
    if punta == "bola":
        p = f"L{x + ancho / 2} {yb - 30} Q{x + ancho / 2} {yb + 10} {x} {yb + 12} Q{x - ancho / 2} {yb + 10} {x - ancho / 2} {yb - 30}"
    elif punta == "rota":
        p = f"L{x + ancho / 2} {yb - 50} L{x + 4} {yb - 34} L{x - ancho / 2} {yb - 44}"
    else:
        p = f"L{x + ancho / 2} {yb - 60} L{x} {yb + 26} L{x - ancho / 2} {yb - 60}"
    talon = f'<rect x="{x - ancho}" y="{y}" width="{ancho * 2}" height="{alto * 0.32}" rx="10" fill="{METAL2}"/>'
    cuerpo = f'<path d="M{x - ancho / 2} {y + alto * 0.3} L{x + ancho / 2} {y + alto * 0.3} {p} Z" fill="{METAL}"/>'
    ojo = f'<ellipse cx="{x}" cy="{yb - 110}" rx="{ancho * 0.22}" ry="26" fill="#fff"/>'
    surco = (f'<rect x="{x - ancho * 0.18}" y="{y + alto * 0.34}" width="{ancho * 0.36}" height="{alto * 0.5}" rx="5" fill="{AZUL}" opacity=".85"/>'
             if ranura else "")
    return (f'<g class="{cls}" data-at="{at}" style="transform-origin:{x}px {y + alto / 2}px;transform-box:view-box">'
            f'<g transform="rotate({rot} {x} {y + alto / 2})">{talon}{cuerpo}{surco}{ojo}</g></g>')


def cono(x, y, color, n=None, at=0.1):
    return (f'<g class="ap" data-at="{at}" style="transform-origin:{x}px {y + 120}px">'
            f'<path d="M{x - 60} {y + 230} L{x - 26} {y} L{x + 26} {y} L{x + 60} {y + 230} Z" fill="{color}"/>'
            + "".join(f'<line x1="{x - 50 + i * 2}" y1="{y + 30 + i * 22}" x2="{x + 50 - i * 2}" y2="{y + 30 + i * 22}" stroke="#fff" stroke-opacity=".25" stroke-width="4"/>' for i in range(9))
            + f'<rect x="{x - 64}" y="{y + 226}" width="128" height="18" rx="6" fill="{METAL2}"/>'
            + (f'<circle cx="{x}" cy="{y - 50}" r="34" fill="{AZUL}"/><text x="{x}" y="{y - 38}" font-size="36" font-weight="800" fill="#fff" text-anchor="middle">{n}</text>' if n else "")
            + "</g>")


COLORES_CONOS = ["#3A7CA5", "#D1495B", "#EDAE49", "#66A182"]


def maquina(at=0.05):
    """Silueta simple de máquina recta industrial."""
    return (f'<g class="ap" data-at="{at}" style="transform-origin:450px 450px">'
            f'<rect x="120" y="610" width="660" height="40" rx="12" fill="{METAL2}"/>'
            f'<path d="M190 610 V330 Q190 250 270 250 H640 Q700 250 700 310 V380 H600 V350 H300 V610 Z" fill="{AZUL}"/>'
            f'<rect x="600" y="380" width="110" height="160" rx="18" fill="{AZUL}"/>'
            f'<rect x="640" y="540" width="16" height="70" fill="{METAL}"/>'
            f'<rect x="620" y="596" width="56" height="14" rx="4" fill="{METAL2}"/>'
            f'<circle cx="240" cy="300" r="30" fill="{AZUL_S}"/>'
            f'<rect x="740" y="290" width="40" height="120" rx="14" fill="{METAL2}"/>'
            f'<rect x="330" y="290" width="200" height="22" rx="11" fill="{AZUL_S}" opacity=".7"/></g>'
            f'<path class="dr" data-at="{at + 0.25}" data-d="0.4" pathLength="1" d="M180 600 H640" stroke="{AMBAR}" stroke-width="7" stroke-dasharray="1" fill="none"/>')


def logo(at=0.05):
    return (f'<g class="ap" data-at="{at}" style="transform-origin:450px 380px"><g transform="translate(250 180) scale(12.5)">'
            f'<rect width="32" height="32" rx="9" fill="{AZUL}"/><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round"/>'
            f'<path d="M20 23.6 27 16.6" stroke="{AMBAR}" stroke-width="2.6" stroke-linecap="round"/></g></g>')


# --- dibujos por escena -----------------------------------------------------------------------------------------------

def _d_puntada_lados():
    return svg(_puntada("ok") + leyenda() + txt(450, 620, "Mira arriba y abajo", 38, AZUL, 800, at=0.55))


def _d_puntada_floja():
    return svg(_puntada("floja", y0=300) + leyenda(780) + perilla(740, 165, 62, "+", at=0.55) + marca(120, 165, False, 0.35))


def _d_puntada_apretada():
    return svg(_puntada("apretada", y0=330) + leyenda(720) + perilla(740, 165, 62, "-", at=0.55) + marca(120, 165, False, 0.35))


def _d_puntada_ok():
    return svg(_puntada("ok") + leyenda() + marca(450, 160, True, 0.55, 60))


def _d_perilla():
    return svg(perilla(450, 380, 210, "+", at=0.08) + txt(450, 720, "Un poco… y prueba otra vez", 40, AZUL, 800, at=0.55))


def _d_conos():
    return svg("".join(cono(180 + i * 180, 300, c, at=0.08 + i * 0.07) for i, c in enumerate(COLORES_CONOS)))


def _d_cortar():
    tijera = (f'<g class="ap" data-at="0.4" style="transform-origin:450px 200px"><circle cx="400" cy="140" r="34" fill="none" stroke="{TINTA}" stroke-width="14"/>'
              f'<circle cx="500" cy="140" r="34" fill="none" stroke="{TINTA}" stroke-width="14"/>'
              f'<path d="M420 170 L520 300 M480 170 L380 300" stroke="{METAL2}" stroke-width="18" stroke-linecap="round"/></g>')
    hilos = "".join(f'<path class="dr" data-at="{0.1 + i * 0.04}" data-d="0.25" pathLength="1" d="M{180 + i * 180} 330 C{180 + i * 180} 260 {300 + i * 60} 240 {330 + i * 60} 160" stroke="{c}" stroke-width="7" fill="none"/>'
                    for i, c in enumerate(COLORES_CONOS))
    return svg("".join(cono(180 + i * 180, 360, c, at=0.03) for i, c in enumerate(COLORES_CONOS)) + hilos + tijera
               + f'<path class="dr" data-at="0.55" data-d="0.15" pathLength="1" d="M200 250 H700" stroke="{ALERTA}" stroke-width="6" stroke-dasharray="1" fill="none"/>')


def _d_nudo():
    viejo = f'<path class="dr" data-at="0.08" data-d="0.3" pathLength="1" d="M60 420 C200 420 300 420 420 410" stroke="{TINTA2}" stroke-width="14" fill="none" stroke-linecap="round"/>'
    nuevo = f'<path class="dr" data-at="0.25" data-d="0.3" pathLength="1" d="M840 420 C700 420 600 420 480 410" stroke="{COLORES_CONOS[1]}" stroke-width="14" fill="none" stroke-linecap="round"/>'
    nudo = (f'<g class="ap" data-at="0.55" style="transform-origin:450px 410px"><circle cx="450" cy="410" r="40" fill="none" stroke="{TINTA}" stroke-width="12"/>'
            f'<path d="M420 380 Q450 440 480 380" stroke="{COLORES_CONOS[1]}" stroke-width="12" fill="none"/></g>')
    return svg(viejo + nuevo + nudo + txt(220, 340, "viejo", 34, TINTA2, 700, at=0.12) + txt(680, 340, "nuevo", 34, COLORES_CONOS[1], 700, at=0.3)
               + txt(450, 560, "Nudo pequeño y firme", 42, AZUL, 800, at=0.65))


def _d_tension_cero():
    return svg("".join(perilla(170 + i * 186, 260, 76, None, at=0.08 + i * 0.06, cero=True) for i in range(4))
               + f'<path class="dr" data-at="0.5" data-d="0.3" pathLength="1" d="M200 600 H700" stroke="{AZUL}" stroke-width="12" fill="none" stroke-linecap="round"/>'
               + f'<path class="ap" data-at="0.75" d="M700 570 L760 600 L700 630 Z" fill="{AZUL}" style="transform-origin:720px 600px"/>'
               + txt(450, 700, "Jala despacio", 40, AZUL, 800, at=0.6))


def _d_ojo_aguja():
    return svg(aguja_dib(330, 120, 560, 34, at=0.05)
               + f'<path class="dr" data-at="0.25" data-d="0.3" pathLength="1" d="M820 560 C700 560 520 560 352 562" stroke="{COLORES_CONOS[2]}" stroke-width="10" fill="none"/>'
               + f'<circle class="ap" data-at="0.5" cx="410" cy="562" r="22" fill="{COLORES_CONOS[2]}" style="transform-origin:410px 562px"/>'
               + marca(560, 420, False, 0.62) + txt(600, 720, "El nudo no pasa", 40, ALERTA, 800, at=0.65))


def _d_orden():
    # el orden entre las dos áncoras cambia según la marca: no se numera cada una (07-12-2026)
    pasos = [("1", "Áncoras (orden del manual)"), ("2", "Aguja derecha"), ("3", "Aguja izquierda")]
    filas = "".join(
        f'<g class="ap" data-at="{0.1 + i * 0.12}" style="transform-origin:200px {150 + i * 150}px">'
        f'<rect x="100" y="{90 + i * 150}" width="700" height="116" rx="24" fill="{AZUL_S if i < 1 else "#fff"}" stroke="{AZUL}" stroke-width="{0 if i < 1 else 4}"/>'
        f'<circle cx="190" cy="{148 + i * 150}" r="38" fill="{AZUL}"/><text x="190" y="{162 + i * 150}" font-size="40" font-weight="800" fill="#fff" text-anchor="middle">{n}</text>'
        f'<text x="260" y="{162 + i * 150}" font-size="42" font-weight="700" fill="{TINTA}">{t}</text></g>'
        for i, (n, t) in enumerate(pasos))
    return svg(filas)


def _d_aguja():
    return svg(aguja_dib(450, 120, 600, 40, at=0.05) + f'<path class="dr" data-at="0.3" data-d="0.4" pathLength="1" d="M120 700 C300 560 380 520 450 610" stroke="{AMBAR}" stroke-width="8" fill="none"/>')


def _fibras(at, rotas=False):
    """Hilos de un tejido de punto (bucles) vistos de cerca."""
    s = ""
    for i in range(7):
        y = 560 + i * 34
        d = f"M80 {y}" + "".join(f" q30 -30 60 0" for _ in range(12))
        s += f'<path class="fd" data-at="{at}" d="{d}" stroke="{TELA2}" stroke-width="8" fill="none"/>'
    return s


def _d_punta_bola():
    return svg(_fibras(0.02) + aguja_dib(450, 40, 560, 48, "bola", at=0.15)
               + f'<circle class="ap" data-at="0.5" cx="450" cy="640" r="90" fill="none" stroke="{VERDE}" stroke-width="8" stroke-dasharray="14 12" style="transform-origin:450px 640px"/>'
               + txt(720, 200, "Punta bola", 44, AZUL, 800, at=0.4) + txt(720, 250, "separa la fibra", 32, TINTA2, 600, at=0.45) + marca(150, 200, True, 0.6))


def _d_punta_normal():
    tela = "".join(f'<line class="fd" data-at="0.02" x1="80" y1="{570 + i * 26}" x2="820" y2="{570 + i * 26}" stroke="{TELA2}" stroke-width="10"/>' for i in range(8))
    return svg(tela + aguja_dib(450, 30, 580, 48, "normal", at=0.15)
               + txt(720, 200, "Punta normal", 44, AZUL, 800, at=0.4) + txt(720, 250, "entra limpio", 32, TINTA2, 600, at=0.45) + marca(150, 200, True, 0.6))


def _d_tabla_agujas():
    filas = [("11", "(75)", "Telas delgadas", 16), ("14", "(90)", "Drill, franela", 24), ("16–18", "(100–110)", "Jean", 34)]
    s = ""
    for i, (n, nm, t, g) in enumerate(filas):
        y = 130 + i * 210
        s += (f'<g class="ap" data-at="{0.1 + i * 0.18}" style="transform-origin:200px {y + 70}px">'
              f'<rect x="70" y="{y}" width="760" height="160" rx="28" fill="#fff" stroke="{AZUL_S}" stroke-width="6"/>'
              f'<rect x="120" y="{y + 30}" width="{g}" height="100" rx="{g / 2}" fill="{METAL}"/>'
              f'<text x="240" y="{y + 82}" font-size="64" font-weight="800" fill="{AZUL}">{n}</text>'
              f'<text x="240" y="{y + 126}" font-size="28" font-weight="600" fill="{TINTA2}">{nm}</text>'
              f'<text x="800" y="{y + 96}" font-size="40" font-weight="700" fill="{TINTA}" text-anchor="end">{t}</text></g>')
    return svg(s)


def _d_aguja_gastada():
    return svg(aguja_dib(300, 100, 560, 40, "rota", at=0.08) + marca(300, 760, False, 0.35, 40)
               + aguja_dib(600, 100, 560, 40, "normal", at=0.5) + marca(600, 760, True, 0.7, 40))


def _d_caja_agujas():
    return svg(f'<g class="ap" data-at="0.08" style="transform-origin:450px 400px"><rect x="210" y="160" width="480" height="480" rx="34" fill="{AZUL}"/>'
               f'<rect x="250" y="200" width="400" height="120" rx="18" fill="#fff"/>'
               f'<text x="450" y="278" font-size="52" font-weight="800" fill="{AZUL}" text-anchor="middle">DB×1 · 14</text>'
               + "".join(f'<rect x="{285 + i * 70}" y="370" width="22" height="230" rx="11" fill="{METAL}"/>' for i in range(5))
               + "</g>" + txt(450, 730, "Sistema y número", 44, AZUL, 800, at=0.5))


def _d_salta():
    linea = "".join(f'<line class="fd" data-at="{0.15 + i * 0.03}" x1="{100 + i * 70}" y1="420" x2="{140 + i * 70}" y2="420" stroke="{AZUL}" stroke-width="12" stroke-linecap="round"/>'
                    for i in range(11) if i not in (3, 7))
    huecos = "".join(f'<circle class="ap" data-at="0.55" cx="{120 + i * 70}" cy="420" r="34" fill="none" stroke="{ALERTA}" stroke-width="6" stroke-dasharray="10 8" style="transform-origin:{120 + i * 70}px 420px"/>'
                     for i in (3, 7))
    return svg(f'<rect class="fd" data-at="0.02" x="60" y="330" width="780" height="180" rx="24" fill="{TELA}"/>' + linea + huecos)


def _d_aguja_fondo():
    barra = f'<rect class="fd" data-at="0.02" x="380" y="40" width="140" height="300" rx="20" fill="{METAL2}"/>'
    return svg(barra + aguja_dib(450, 300, 460, 40, at=0.1)
               + f'<path class="dr" data-at="0.4" data-d="0.25" pathLength="1" d="M620 640 V320" stroke="{AZUL}" stroke-width="12" fill="none" stroke-linecap="round"/>'
               + f'<path class="ap" data-at="0.62" d="M590 330 L620 270 L650 330 Z" fill="{AZUL}" style="transform-origin:620px 300px"/>'
               + txt(700, 500, "hasta", 40, AZUL, 800, "start", at=0.6) + txt(700, 550, "el fondo", 40, AZUL, 800, "start", at=0.62))


def _d_ranura():
    return svg(aguja_dib(450, 80, 640, 60, at=0.05, ranura=True)
               + f'<path class="dr" data-at="0.3" data-d="0.35" pathLength="1" d="M120 120 C160 300 380 500 446 610" stroke="{AMBAR}" stroke-width="9" fill="none"/>'
               + txt(170, 760, "Ranura larga", 36, AZUL, 800, "start", at=0.5) + txt(170, 800, "del lado del hilo", 30, TINTA2, 600, "start", at=0.55))


def _d_aguja_doblada():
    return svg(aguja_dib(300, 100, 560, 40, at=0.08, rot=12) + marca(300, 760, False, 0.35, 40)
               + aguja_dib(600, 100, 560, 40, at=0.5) + marca(600, 760, True, 0.7, 40))


def _d_prensatelas():
    return svg(f'<rect class="fd" data-at="0.02" x="380" y="60" width="140" height="380" rx="20" fill="{METAL2}"/>'
               f'<g class="ap" data-at="0.15" style="transform-origin:450px 520px"><path d="M330 520 H570 L540 560 H360 Z" fill="{METAL}"/></g>'
               f'<path class="dr" data-at="0.35" data-d="0.2" pathLength="1" d="M660 600 V420" stroke="{AZUL}" stroke-width="12" fill="none" stroke-linecap="round"/>'
               f'<path class="ap" data-at="0.52" d="M630 430 L660 370 L690 430 Z" fill="{AZUL}" style="transform-origin:660px 400px"/>'
               + "".join(f'<ellipse class="ap" data-at="0.6" cx="180" cy="{200 + i * 70}" rx="70" ry="22" fill="{METAL}" style="transform-origin:180px {200 + i * 70}px"/>' for i in range(2))
               + f'<path class="dr" data-at="0.65" data-d="0.25" pathLength="1" d="M60 150 C180 230 180 250 180 300 C200 380 380 380 440 480" stroke="{AMBAR}" stroke-width="8" fill="none"/>'
               + txt(180, 120, "discos de tensión", 30, TINTA2, 700, at=0.62) + txt(660, 680, "prensatelas arriba", 34, AZUL, 800, at=0.55))


def _d_aceitera():
    return svg(f'<g class="ap" data-at="0.05" style="transform-origin:420px 560px">'
               f'<rect x="260" y="540" width="320" height="170" rx="36" fill="{AZUL}"/>'
               f'<path d="M290 545 L400 400 H440 L550 545 Z" fill="{AZUL}"/>'
               f'<rect x="395" y="370" width="50" height="40" rx="10" fill="{METAL2}"/>'
               f'<path d="M430 380 L700 150" stroke="{METAL}" stroke-width="22" stroke-linecap="round"/>'
               f'<rect x="300" y="600" width="240" height="20" rx="10" fill="#fff" opacity=".25"/></g>'
               f'<path class="ap" data-at="0.45" d="M712 175 C696 210 728 222 728 200 C728 188 718 182 712 175 Z" fill="{AMBAR}" style="transform-origin:715px 200px"/>'
               f'<path class="ap" data-at="0.6" d="M722 245 C706 280 738 292 738 270 C738 258 728 252 722 245 Z" fill="{AMBAR}" style="transform-origin:725px 270px"/>')


def _d_enchufe():
    return svg(f'<rect class="fd" data-at="0.02" x="560" y="250" width="220" height="320" rx="28" fill="#fff" stroke="{METAL}" stroke-width="8"/>'
               f'<rect class="fd" data-at="0.02" x="625" y="350" width="22" height="70" rx="8" fill="{TINTA2}"/><rect class="fd" data-at="0.02" x="693" y="350" width="22" height="70" rx="8" fill="{TINTA2}"/>'
               f'<g class="ap" data-at="0.2" style="transform-origin:330px 410px"><rect x="230" y="330" width="200" height="160" rx="30" fill="{AZUL}"/>'
               f'<rect x="430" y="365" width="70" height="20" rx="6" fill="{METAL}"/><rect x="430" y="435" width="70" height="20" rx="6" fill="{METAL}"/>'
               f'<path d="M230 410 C120 410 120 600 60 640" stroke="{AZUL}" stroke-width="18" fill="none"/></g>'
               + f'<path class="dr" data-at="0.5" data-d="0.2" pathLength="1" d="M520 300 L440 300" stroke="{ALERTA}" stroke-width="10" fill="none" stroke-linecap="round"/>'
               + txt(450, 720, "Siempre primero", 42, AZUL, 800, at=0.6))


def _d_brocha():
    dientes = "".join(f'<rect class="fd" data-at="0.02" x="{260 + i * 70}" y="440" width="40" height="70" rx="8" fill="{METAL}"/>' for i in range(6))
    pelusa = "".join(f'<circle class="pel" data-at="0.35" cx="{280 + i * 63}" cy="{430 - (i % 3) * 12}" r="{20 + (i % 2) * 8}" fill="{TELA2}"/>' for i in range(7))
    brocha = (f'<g class="brocha" data-at="0.2" style="transform-origin:450px 300px"><rect x="430" y="80" width="40" height="230" rx="16" fill="{AMBAR}"/>'
              f'<rect x="410" y="300" width="80" height="40" rx="8" fill="{METAL2}"/><path d="M410 340 H490 L500 420 H400 Z" fill="{TINTA}"/></g>')
    return svg(f'<rect class="fd" data-at="0.02" x="200" y="420" width="500" height="120" rx="20" fill="{METAL2}"/>' + dientes + pelusa + brocha
               + txt(450, 690, "Sin soplar", 44, ALERTA, 800, at=0.65))


def _d_nivel():
    return svg(f'<g class="ap" data-at="0.05" style="transform-origin:450px 400px"><rect x="300" y="140" width="300" height="520" rx="40" fill="#fff" stroke="{METAL}" stroke-width="10"/>'
               f'<rect x="300" y="430" width="300" height="230" rx="0" fill="{AMBAR}" opacity=".55" class="nivel"/></g>'
               f'<line class="dr" data-at="0.3" data-d="0.15" pathLength="1" x1="270" y1="330" x2="630" y2="330" stroke="{AZUL}" stroke-width="8"/>'
               f'<line class="dr" data-at="0.38" data-d="0.15" pathLength="1" x1="270" y1="530" x2="630" y2="530" stroke="{AZUL}" stroke-width="8"/>'
               + txt(680, 342, "H", 46, AZUL, 800, "start", at=0.35) + txt(680, 542, "L", 46, AZUL, 800, "start", at=0.42)
               + marca(170, 430, True, 0.65))


def _d_aceites():
    buena = (f'<g class="ap" data-at="0.1" style="transform-origin:270px 450px"><rect x="190" y="260" width="160" height="380" rx="30" fill="#FFF7DE" stroke="{AMBAR}" stroke-width="8"/>'
             f'<rect x="240" y="200" width="60" height="70" rx="10" fill="{AMBAR}"/><text x="270" y="470" font-size="34" font-weight="800" fill="{TINTA}" text-anchor="middle">coser</text></g>')
    mala = (f'<g class="ap" data-at="0.35" style="transform-origin:630px 450px"><rect x="540" y="300" width="180" height="340" rx="16" fill="#3A2E25"/>'
            f'<rect x="680" y="250" width="40" height="70" rx="8" fill="#3A2E25"/><text x="630" y="490" font-size="34" font-weight="800" fill="#fff" text-anchor="middle">carro</text></g>')
    return svg(buena + mala + marca(270, 720, True, 0.55, 44) + marca(630, 720, False, 0.65, 44))


def _d_retazo():
    return svg(f'<g class="ap" data-at="0.05" style="transform-origin:450px 420px"><path d="M170 240 L720 210 L760 600 L200 640 Z" fill="{TELA}"/></g>'
               f'<path class="dr" data-at="0.3" data-d="0.45" pathLength="1" d="M230 420 L700 400" stroke="{AZUL}" stroke-width="9" stroke-dasharray="1" fill="none"/>'
               + "".join(f'<line class="fd" data-at="{0.3 + i * 0.04}" x1="{240 + i * 52}" y1="{419 - i * 2}" x2="{270 + i * 52}" y2="{418 - i * 2}" stroke="{AZUL}" stroke-width="10" stroke-linecap="round"/>' for i in range(9))
               + txt(450, 740, "Unos minutos", 42, AZUL, 800, at=0.6))


def _d_maquina():
    return svg(maquina())


def _d_logo():
    return svg(logo())


DIBUJOS = {k[3:]: v for k, v in globals().items() if k.startswith("_d_")}
