"""Exporta los talleres y proveedores que juntó el buscador de Hipertex a un JSON
que ChambaTex importa con `manage.py importar_hipertex`.

Se corre con el Python de Hipertex (tiene sus dependencias):
    D:\\proyectos\\hipertex\\hipertex-publicar\\.venv\\Scripts\\python.exe scripts\\exportar_hipertex.py

El archivo de salida (datos/hipertex.json) tiene celulares: se queda en la PC
(datos/ está en .gitignore). ChambaTex solo guarda una huella del celular.
"""
import json
import re
import sys
from pathlib import Path

CENTRAL = Path(r"D:\proyectos\hipertex\hipertex-central")
SALIDA = Path(__file__).resolve().parent.parent / "datos" / "hipertex.json"

sys.path.insert(0, str(CENTRAL))
import directorio  # noqa: E402  (módulo de hipertex-central)


# Solo publicaciones públicas que cualquiera puede abrir: posts de grupos de Facebook y videos de TikTok.
# Nunca invitaciones a grupos de WhatsApp (son privados) ni chats.
ENLACE_OK = re.compile(r"^https://(www\.)?(facebook\.com/groups/[\w.\-]+/posts/\d+/?|tiktok\.com/@[\w.\-]+/video/\d+)$")

CLIENTES = "Buscan taller (clientes)"
BUSCA_PERSONAL = "Buscan personal (posibles clientes)"


def _actividad(c):
    """Cuántos anuncios distintos, el último (solo fecha), en qué redes y los enlaces públicos: sin textos ni nombres."""
    redes = sorted({a.get("red") for a in c.get("avisos", []) if a.get("red")})
    return {"anuncios": len(c.get("avisos", [])), "ultimo": (c.get("ultima") or "")[:10], "redes": redes,
            "enlaces": _enlaces(c)}


def _enlaces(c, maximo=3):
    """Los anuncios públicos más recientes (para que cualquiera pueda comprobar de dónde sale la ficha)."""
    vistos, salida = set(), []
    for a in sorted(c.get("avisos", []), key=lambda a: a.get("fecha") or "", reverse=True):
        url = (a.get("url") or "").split("?")[0]
        if url in vistos or not ENLACE_OK.match(url):
            continue
        vistos.add(url)
        salida.append({"url": url, "red": a.get("red") or "", "fecha": (a.get("fecha") or "")[:10]})
        if len(salida) >= maximo:
            break
    return salida


def main():
    d = directorio._armar()
    filas, clientes = [], 0
    for t in d.get("talleres", []):
        cats = t.get("categorias") or []
        if cats and all(c == CLIENTES for c in cats):
            clientes += 1  # piden taller: son clientes, no tienen ficha
            continue
        filas.append({"tipo": "taller", "clave": t.get("clave"), "tel": t.get("tel") or "", "zona": t.get("zona") or "",
                      "prendas": t.get("prendas") or [], "maquinas": t.get("maquinas") or [], "servicios": [],
                      "busca_personal": BUSCA_PERSONAL in cats, **_actividad(t)})
    for s in d.get("servicios", []):
        filas.append({"tipo": "proveedor", "clave": s.get("clave"), "tel": s.get("tel") or "", "zona": s.get("zona") or "",
                      "prendas": [], "maquinas": s.get("maquinas") or [], "servicios": s.get("servicios") or [],
                      "busca_personal": False, **_actividad(s)})
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(filas, ensure_ascii=False), encoding="utf-8")
    print(f"{len(filas)} fichas exportadas a {SALIDA} ({clientes} clientes omitidos)")


if __name__ == "__main__":
    main()
