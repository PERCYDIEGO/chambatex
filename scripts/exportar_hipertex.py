"""Exporta los talleres y proveedores que juntó el buscador de Hipertex a un JSON
que ChambaTex importa con `manage.py importar_hipertex`.

Se corre con el Python de Hipertex (tiene sus dependencias):
    D:\\proyectos\\hipertex\\hipertex-publicar\\.venv\\Scripts\\python.exe scripts\\exportar_hipertex.py

El archivo de salida (datos/hipertex.json) tiene celulares: se queda en la PC
(datos/ está en .gitignore). ChambaTex solo guarda una huella del celular.
"""
import json
import sys
from pathlib import Path

CENTRAL = Path(r"D:\proyectos\hipertex\hipertex-central")
SALIDA = Path(__file__).resolve().parent.parent / "datos" / "hipertex.json"

sys.path.insert(0, str(CENTRAL))
import directorio  # noqa: E402  (módulo de hipertex-central)


def main():
    d = directorio._armar()
    filas = []
    for t in d.get("talleres", []):
        filas.append({"tipo": "taller", "clave": t.get("clave"), "tel": t.get("tel") or "", "zona": t.get("zona") or "",
                      "prendas": t.get("prendas") or [], "maquinas": t.get("maquinas") or [], "servicios": []})
    for s in d.get("servicios", []):
        filas.append({"tipo": "proveedor", "clave": s.get("clave"), "tel": s.get("tel") or "", "zona": s.get("zona") or "",
                      "prendas": [], "maquinas": s.get("maquinas") or [], "servicios": s.get("servicios") or []})
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(filas, ensure_ascii=False), encoding="utf-8")
    print(f"{len(filas)} fichas exportadas a {SALIDA}")


if __name__ == "__main__":
    main()
