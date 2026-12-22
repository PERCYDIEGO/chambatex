"""Celulares que el propio anuncio trae en el texto o en la foto (Percy 21-12-2026: «hay post que sí tienen número, solo
que por tu lógica lo tachaste; deberían tener el link que tienen los que tienen número visible»).

ChambaTex tapa todo celular en el texto y en la foto. Aquí se rescata para el botón de WhatsApp, que pasa por
/contactar/ y nunca escribe el número en la página.

Como programa se corre con el Python de ChambaTex (necesita Pillow y el OCR de Windows); exportar_hipertex.py lo llama:
    python scripts\\telefonos_fotos.py <carpeta de fotos> <memoria.json>     (nombres de fotos por la entrada, uno por línea)
La memoria guarda {foto: [firma, celular o ""]} en datos/ (está en .gitignore): cada foto se lee una sola vez.
"""
import json
import os
import re
import sys
from pathlib import Path

RE_SERIE = re.compile(r"(?<!\d)(?:\+?\s?51[\s.,\-/()]{0,3})?(9(?:[\s.,\-/()*#_]{0,2}\d){8})(?!\d)")
RE_GRUPOS = {(9,), (3, 3, 3), (3, 6), (6, 3), (3, 2, 2, 2), (5, 4), (4, 5), (1, 8), (1, 4, 4)}
# «WhatsApp 94 34 50 781»: con otro reparto solo vale si justo antes dice que es para escribir o llamar
RE_ANTES = re.compile(r"(?:whats?s?app?|wasap|wsp|wtsp|\bcel\w*|\btel[eé]?f?\w*|llam\w+|escr[ií]b\w+|cont[aá]ct\w+|n[uú]mero)\W*(?:al\W*)?$", re.I)
MAX_POR_VUELTA = 250  # ~35 s; lo que falte se lee en la siguiente vuelta


def celulares_en(texto) -> list[str]:
    """Celulares peruanos (9 cifras que empiezan en 9), también «9 8 7 6 5 4 3 2 1» o «9/8/7/…».
    Una lista de tallas o precios («90 92 94 96 9») no es un celular: se pide un reparto de cifras conocido."""
    salida = []
    for m in RE_SERIE.finditer(texto or ""):
        grupos = tuple(len(g) for g in re.findall(r"\d+", m[1]))
        if grupos in RE_GRUPOS or grupos.count(1) >= 5 or RE_ANTES.search(texto[max(0, m.start() - 30):m.start()]):
            numero = re.sub(r"\D", "", m[1])
            if numero not in salida:
                salida.append(numero)
    return salida


def _firma(ruta):
    st = ruta.stat()
    return f"{st.st_size}-{int(st.st_mtime)}"


def _cargar(memoria):
    try:
        return json.loads(memoria.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def leer(nombres, carpeta, memoria, maximo=MAX_POR_VUELTA) -> dict[str, str]:
    """{foto: celular} de las fotos con número en la parte del aviso (nunca en la cabecera ni en los comentarios)."""
    from directorio.fotos_anuncio import ocr_cajas, texto_del_aviso

    carpeta, memoria = Path(carpeta), Path(memoria)
    guardado = {n: v for n, v in _cargar(memoria).items() if (carpeta / n).is_file()}
    nombres = [n for n in dict.fromkeys(nombres) if n and (carpeta / n).is_file()]
    faltan = [n for n in nombres if (guardado.get(n) or [""])[0] != _firma(carpeta / n)][:maximo]
    if faltan:
        firmas = {n: _firma(carpeta / n) for n in faltan}
        for ruta, lineas in ocr_cajas([str(carpeta / n) for n in faltan], timeout=240).items():
            nombre = Path(ruta).name
            try:
                hallados = celulares_en("\n".join(texto_del_aviso(ruta, lineas)))
            except (OSError, ValueError):
                continue
            if nombre in firmas:
                guardado[nombre] = [firmas[nombre], hallados[0] if hallados else ""]
        memoria.parent.mkdir(exist_ok=True)
        tmp = memoria.with_suffix(".tmp")
        tmp.write_text(json.dumps(guardado), encoding="utf-8")
        os.replace(tmp, memoria)
    return {n: guardado[n][1] for n in nombres if n in guardado and guardado[n][1]}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.stdin.reconfigure(encoding="utf-8")
    print(json.dumps(leer(sys.stdin.read().splitlines(), sys.argv[1], sys.argv[2])))
