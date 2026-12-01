"""Segunda pasada de privacidad/marca sobre el reel v3 (cuadros ya compuestos) para el v4.
Pixela: líneas que dicen «Hipertex», cualquier secuencia de >=7 dígitos (aunque esté cortada) y la franja inferior
y >= 1840 (texto cortado por el borde que el OCR no lee; queda bajo la interfaz de Reels/TikTok).
Las cajas se propagan a los cuadros vecinos (±3) con margen para cubrir fallos del OCR.
Uso: python tapar_v4.py <dir_cuadros> <ocr.jsonl> <dir_salida> <ultimo_cuadro_con_grabacion>"""
import json, re, sys
from pathlib import Path
from PIL import Image, ImageFilter

ENT, OCR, SAL, ULT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4])
SAL.mkdir(parents=True, exist_ok=True)
TRAD = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", "S": "5", "B": "8"})
cajas = {}
for linea in OCR.read_text(encoding="utf-8").splitlines():
    d = json.loads(linea); res = []
    for pal in d["l"] or []:
        if pal and isinstance(pal[0], str): pal = [pal]
        texto = " ".join(w[0] for w in pal)
        caja = (min(w[1] for w in pal), min(w[2] for w in pal), max(w[1] + w[3] for w in pal), max(w[2] + w[4] for w in pal))
        if re.search(r"h[i1l]per\s*tex", texto, re.I): res.append(caja)
        # solo se «corrigen» letras→dígitos en palabras que ya tienen algún dígito real (si no, todo texto parece número)
        ws = [(w[0].translate(TRAD) if re.search(r"\d", w[0]) else w[0], w) for w in pal]
        for j, (t, w) in enumerate(ws):
            if len(re.findall(r"\d", t)) >= 7: res.append((w[1], w[2], w[1] + w[3], w[2] + w[4]))
            for L in (2, 3):   # celular partido en 2-3 palabras: 9xx xxx xxx
                grupo = ws[j:j + L]
                if len(grupo) == L and re.fullmatch(r"9\d{8}", re.sub(r"[\s.\-]", "", "".join(g[0] for g in grupo))):
                    for _, g in grupo: res.append((g[1], g[2], g[1] + g[3], g[2] + g[4]))
    cajas[int(Path(d["f"]).stem)] = res

def pixelar(im, x0, y0, x1, y1, k=14):
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1)
    if x1 - x0 < 3 or y1 - y0 < 3: return
    r = im.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(6))
    r = r.resize((max(1, (x1 - x0) // k), max(1, (y1 - y0) // k)), Image.BILINEAR).resize((x1 - x0, y1 - y0), Image.NEAREST)
    im.paste(r, (x0, y0))

n_tot = 0
for p in sorted(ENT.glob("*.png")):
    i = int(p.stem); im = Image.open(p).convert("RGB")
    if i <= ULT:
        for k in range(i - 3, i + 4):
            for (x0, y0, x1, y1) in cajas.get(k, []):
                pixelar(im, x0 - 12, y0 - 28, x1 + 12, y1 + 28); n_tot += 1
        pixelar(im, 0, 1840, 1080, 1920)
    im.save(SAL / p.name)
print("cuadros", len(list(SAL.glob('*.png'))), "cajas aplicadas", n_tot)
