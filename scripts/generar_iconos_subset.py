"""Íconos Phosphor propios y recortados (council móvil 18-11-2026).

Antes: script de unpkg que cargaba los 6 grotores (~340 KB, otro dominio, íconos vacíos varios segundos en 3G).
Ahora: static/vendor/phosphor/ con solo los íconos que usa la web (regular + relleno).

    python scripts\\generar_iconos_subset.py <carpeta con regular.css, fill.css, Phosphor-regular.woff2, Phosphor-fill.woff2>

Vuelve a correrlo si agregas un ícono nuevo (en plantillas, código o en los catálogos del admin).
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from fontTools import subset

R = Path(__file__).resolve().parents[1]
FUENTE = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "datos" / "_phosphor_descarga"
DESTINO = R / "static" / "vendor" / "phosphor"
EXTENSIONES = {".html", ".js", ".py", ".txt"}
NO = {".venv", "node_modules", "staticfiles", "datos", "media", ".git"}


def usados() -> set[str]:
    nombres = set()
    for p in R.rglob("*"):
        if p.suffix in EXTENSIONES and not any(x in p.parts for x in NO) and ".bak" not in p.name:
            nombres |= set(re.findall(r"\bph-([a-z0-9-]+)", p.read_text(encoding="utf-8", errors="ignore")))
    # íconos guardados en la base (catálogos editables en el admin)
    r = subprocess.run([str(R / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c",
                        "from directorio.models import Servicio, Rubro;"
                        "print(' '.join(set(Servicio.objects.values_list('icono', flat=True)) | set(Rubro.objects.values_list('icono', flat=True))))"],
                       cwd=R, capture_output=True, text=True)
    nombres |= set(re.findall(r"ph-([a-z0-9-]+)", r.stdout))
    return nombres - {"fill"}


def reglas(css: str, prefijo: str) -> dict[str, str]:
    """{nombre: codigo} de '.ph.ph-acorn:before { content: "\\eb9a"; }'."""
    pattern = r"\." + prefijo + r"\.ph-([a-z0-9-]+):before\s*\{\s*content:\s*\"\\([0-9a-f]+)\""
    return {m.group(1): m.group(2) for m in re.finditer(pattern, css)}


def main():
    from fontTools.ttLib import TTFont

    nombres = usados()
    reg = reglas((FUENTE / "regular.css").read_text(encoding="utf-8"), "ph")
    fil = reglas((FUENTE / "fill.css").read_text(encoding="utf-8"), "ph-fill")
    faltan = sorted(n for n in nombres if n not in reg and n not in fil)
    nombres = sorted(n for n in nombres if n in reg or n in fil)
    DESTINO.mkdir(parents=True, exist_ok=True)
    for archivo, tabla, salida in (("Phosphor-regular.woff2", reg, "Phosphor.woff2"),
                                   ("Phosphor-fill.woff2", fil, "Phosphor-Fill.woff2")):
        cods = [int(tabla[n], 16) for n in nombres if n in tabla]
        opciones = subset.Options()
        opciones.flavor = "woff2"
        opciones.layout_features = []
        f = subset.load_font(str(FUENTE / archivo), opciones)
        s = subset.Subsetter(opciones)
        s.populate(unicodes=cods)
        s.subset(f)
        subset.save_font(f, str(DESTINO / salida), opciones)

    # Eliminar tablas problemáticas que pueden causar problemas de renderizado
    # GPOS y GSUB pueden contener referencias a glyphs que ya no existen
    for salida in ("Phosphor.woff2", "Phosphor-Fill.woff2"):
        font_path = DESTINO / salida
        font = TTFont(str(font_path))
        for tabla in ["GPOS", "GSUB"]:
            if tabla in font:
                del font[tabla]
        font.save(str(font_path))

    vr = hashlib.md5((DESTINO / "Phosphor.woff2").read_bytes()).hexdigest()[:8]
    vf = hashlib.md5((DESTINO / "Phosphor-Fill.woff2").read_bytes()).hexdigest()[:8]
    base = """/* Phosphor Icons (MIT) recortado: solo los íconos que usa ChambaTex. Generado por scripts/generar_iconos_subset.py */
@font-face{font-family:"Phosphor";src:url("Phosphor.woff2?v=VR") format("woff2");font-weight:normal;font-style:normal;font-display:block}
@font-face{font-family:"Phosphor-Fill";src:url("Phosphor-Fill.woff2?v=VF") format("woff2");font-weight:normal;font-style:normal;font-display:block}
.ph,.ph-fill{font-style:normal;font-variant:normal;text-transform:none;line-height:1;speak:never;
  -webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;display:inline-block}
.ph{font-family:"Phosphor"!important}
.ph-fill{font-family:"Phosphor-Fill"!important}
"""
    base = base.replace("VR", vr).replace("VF", vf)
    lineas = [f'.ph.ph-{n}:before{{content:"\\{reg[n]}"}}' for n in nombres if n in reg]
    lineas += [f'.ph-fill.ph-{n}:before{{content:"\\{fil[n]}"}}' for n in nombres if n in fil]
    (DESTINO / "phosphor.css").write_text(base + "\n".join(lineas) + "\n", encoding="utf-8")
    pesos = {p.name: p.stat().st_size for p in DESTINO.iterdir()}
    print(f"{len(nombres)} íconos · {pesos}")
    if faltan:
        print("no existen en Phosphor (revisar):", faltan)


if __name__ == "__main__":
    main()