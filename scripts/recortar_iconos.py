"""Arma static/vendor/phosphor/ solo con los íconos que usa la web (antes se bajaban ~1,500 desde unpkg).

Correr cuando se use un ícono nuevo:
    python -I scripts/recortar_iconos.py      (necesita fontTools: pip install --target <carpeta> fonttools)
Fuente completa (Phosphor 2.1.1, licencia MIT) en herramientas/phosphor/.
"""
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "herramientas" / "phosphor"
SALIDA = RAIZ / "static" / "vendor" / "phosphor"
EXTRA = {"share-network", "whatsapp-logo", "bell-ringing", "arrow-down", "users", "lightning"}  # se usan desde JS o pronto


def usados():
    nombres = set(EXTRA)
    for p in list((RAIZ / "templates").rglob("*.html")) + list((RAIZ / "static" / "js").glob("*.js")) + list(RAIZ.glob("*/**/*.py")):
        if ".venv" in p.parts or ".bak" in p.name or "herramientas" in p.parts:
            continue
        nombres |= set(re.findall(r"ph-([a-z0-9-]+)", p.read_text(encoding="utf-8", errors="ignore")))
    try:  # íconos guardados en el catálogo (Servicio.icono, Rubro.icono)
        sys.path.insert(0, str(RAIZ))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from directorio.models import Rubro, Servicio
        for m in (Servicio, Rubro):
            nombres |= {i.replace("ph-", "") for i in m.objects.values_list("icono", flat=True) if i}
    except Exception as e:  # sin BD igual sirve con lo de las plantillas
        print("aviso: no leí el catálogo:", e)
    return nombres - {"fill", "bold", "light", "thin", "duotone"}


def recortar(peso, archivo_css, fuente, familia, nombres):
    from fontTools import subset
    css = (FUENTE / archivo_css).read_text(encoding="utf-8")
    reglas = dict(re.findall(r'\.ph(?:-fill)?\.ph-([a-z0-9-]+):before\s*\{\s*content:\s*"\W([0-9a-f]+)";\s*\}', css))
    faltan = sorted(n for n in nombres if n not in reglas)
    elegidos = {n: reglas[n] for n in sorted(nombres) if n in reglas}
    opciones = subset.Options()
    opciones.flavor = "woff2"
    opciones.layout_features = []
    letra = subset.load_font(str(FUENTE / fuente), opciones)
    sub = subset.Subsetter(opciones)
    sub.populate(unicodes=[int(c, 16) for c in elegidos.values()])
    sub.subset(letra)
    destino = SALIDA / fuente
    subset.save_font(letra, str(destino), opciones)
    clase = ".ph" if peso == "regular" else ".ph-fill"
    cabecera = (f'@font-face{{font-family:"{familia}";src:url("./{fuente}") format("woff2");font-weight:normal;font-style:normal;font-display:block}}\n'
                f'{clase}{{font-family:"{familia}"!important;speak:never;font-style:normal;font-weight:normal;font-variant:normal;'
                'text-transform:none;line-height:1;letter-spacing:normal;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}\n')
    barra = chr(92)  # «\» de los códigos CSS
    cuerpo = "".join(f'{clase}.ph-{n}:before{{content:"{barra}{c}"}}\n' for n, c in elegidos.items())
    return cabecera + cuerpo, destino.stat().st_size, faltan


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    nombres = usados()
    css = "/* Phosphor Icons 2.1.1 (MIT) recortado: scripts/recortar_iconos.py */\n"
    for peso, archivo, fuente, familia in (("regular", "regular.css", "Phosphor.woff2", "Phosphor"),
                                           ("fill", "fill.css", "Phosphor-Fill.woff2", "Phosphor-Fill")):
        bloque, peso_kb, faltan = recortar(peso, archivo, fuente, familia, nombres)
        css += bloque
        print(f"{peso}: {fuente} {peso_kb / 1024:.1f} KB" + (f" · no existen: {faltan}" if faltan else ""))
    (SALIDA / "iconos.css").write_text(css, encoding="utf-8")
    print(f"{len(nombres)} íconos · iconos.css {len(css) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
