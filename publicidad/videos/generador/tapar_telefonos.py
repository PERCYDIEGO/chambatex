"""Pixela solo los teléfonos detectados por OCR en cada cuadro. Uso: entrada_dir salida_dir ocr*.jsonl [extra.json]"""
import json, re, sys
from pathlib import Path
from PIL import Image

ENT, SAL = Path(sys.argv[1]), Path(sys.argv[2]); SAL.mkdir(parents=True, exist_ok=True)
jsonls = [p for p in sys.argv[3:] if p.endswith(".jsonl")]
extra = json.loads(Path(sys.argv[-1]).read_text()) if sys.argv[-1].endswith(".json") else {}

TRAD = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", "S": "5", "B": "8"})
def digitos(t):
    return re.sub(r"\D", "", t.translate(TRAD))
def es_num(t):
    t2 = re.sub(r"[.\-()+/,:]", "", t.translate(TRAD))
    return t2.isdigit()

cajas = {}
for jp in jsonls:
    for linea in Path(jp).read_text(encoding="utf-8").splitlines():
        d = json.loads(linea); f = d["f"]; res = []
        for pal in d["l"] or []:
            if pal and isinstance(pal[0], str): pal = [pal]   # ConvertTo-Json aplana listas de 1
            run = []
            def cerrar():
                if sum(len(digitos(w[0])) for w in run) >= 7:
                    res.append((min(w[1] for w in run), min(w[2] for w in run),
                                max(w[1] + w[3] for w in run), max(w[2] + w[4] for w in run)))
            for w in pal:
                if w[0].upper() == w[0] and "WHATSAPP" in w[0] and w[4] >= 12:   # afiche: el número va debajo de «WHATSAPP»
                    res.append((max(0, w[1] - 70), w[2] + w[4], w[1] + w[3] + 70, w[2] + w[4] + 34))
                if len(re.findall(r"\d", w[0])) >= 7:          # palabra con teléfono pegado (cel907..., al995...)
                    res.append((w[1], w[2], w[1] + w[3], w[2] + w[4]))
                if es_num(w[0]): run.append(w)
                else: cerrar(); run = []
            cerrar()
        cajas[f] = res

import numpy as np
nombres = sorted(p.name for p in ENT.glob("*.png"))
# desplazamiento vertical del scroll entre cuadros consecutivos (perfil de filas, se excluye la cabecera fija)
TOP = 72
perf = [np.asarray(Image.open(ENT / n).convert("L"), dtype=np.float32)[TOP:].mean(axis=1) for n in nombres]
def corr(a, b, R=160):
    mejor, dy0 = -1e18, 0
    a = a - a.mean(); b = b - b.mean(); L = len(a)
    for dy in range(-R, R + 1):   # b[y] ~ a[y + dy]  (contenido sube dy px)
        if dy >= 0: x, y = a[dy:], b[:L - dy]
        else: x, y = a[:L + dy], b[-dy:]
        v = float(np.dot(x, y)) / len(x)
        if v > mejor: mejor, dy0 = v, dy
    return dy0
paso = [0] + [corr(perf[i - 1], perf[i]) for i in range(1, len(nombres))]
acum = np.cumsum(paso)   # posición de scroll de cada cuadro
VENT = 14
total = 0
for i, n in enumerate(nombres):
    im = Image.open(ENT / n).convert("RGB")
    usar = []
    for k in range(max(0, i - VENT), min(len(nombres), i + VENT + 1)):   # propaga cajas siguiendo el scroll
        d = int(acum[i] - acum[k])
        for (x0, y0, x1, y1) in cajas.get(nombres[k], []):
            if y0 < TOP - 10 and k != i: continue
            ny0, ny1 = y0 - d, y1 - d
            if ny1 > TOP or k == i: usar.append((x0, max(TOP if k != i else 0, ny0), x1, ny1))
    usar += [tuple(c) for c in extra.get(n, [])]
    for (x0, y0, x1, y1) in usar:
        x0, y0 = max(0, x0 - 5), max(0, y0 - 4); x1, y1 = min(im.width, x1 + 5), min(im.height, y1 + 4)
        if x1 - x0 < 3 or y1 - y0 < 3: continue
        reg = im.crop((x0, y0, x1, y1))
        reg = reg.resize((max(1, (x1 - x0) // 7), max(1, (y1 - y0) // 7)), Image.BILINEAR).resize((x1 - x0, y1 - y0), Image.NEAREST)
        im.paste(reg, (x0, y0))
    total += len(cajas.get(n, []))
    im.save(SAL / n)
print("cuadros", len(nombres), "teléfonos detectados (suma por cuadro)", total)
