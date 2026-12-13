"""Enviar leads por WhatsApp desde el bot de Telegram (Percy 08-12-2026).

Pasos en UN solo mensaje que se va editando.
"""
import re
import unicodedata

TIPOS = [  # (clave, boton, nombre en mensaje)
    ("clientes", "Clientes con pedido", "pedidos de clientes"),
    ("talleres", "Talleres", "talleres"),
    ("maquinistas", "Maquinistas", "maquinistas"),
    ("personal", "Talleres que buscan personal", "talleres que buscan personal"),
    ("maquinas", "Maquinas en venta", "maquinas en venta"),
]
# filtros por tipo: (campo, etiqueta, prefijo_resumen)
FILTROS = {
    "clientes":   [("prenda", "prenda"), ("zona", "zona")],
    "talleres":   [("prenda", "prenda"), ("zona", "zona")],
    "maquinistas":[("especialidad", "tipo de maquinista"), ("zona", "zona")],
    "personal":   [("especialidad", "tipo de maquinista"), ("zona", "zona")],
    "maquinas":   [("tipo_maquina", "tipo de maquina"), ("marca", "marca"), ("zona", "zona")],
}
CANTIDADES = (5, 10, 20)
TOPE_DIA = 30
MAX_POR_ENVIO = 30


def plano(texto):
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def normalizar_numero(texto):
    d = re.sub(r"\D", "", str(texto or ""))
    if d.startswith("51") and len(d) == 11:
        d = d[2:]
    return d if len(d) == 9 and d.startswith("9") else ""


def bonito(tel):
    return f"{tel[:3]} {tel[3:6]} {tel[6:]}" if len(tel) == 9 else tel


def nombre_tipo(clave, boton=False):
    for k, b, n in TIPOS:
        if k == clave:
            return b if boton else n
    return clave


def pasos_de(tipo):
    # tel, tipo, ...filtros..., cantidad
    return ["tel", "tipo"] + [f for f, _ in FILTROS.get(tipo, [("zona", "zona")])] + ["cantidad"]


def resumen(w, prendas=None, zonas=None, especialidades=None, tipos_maquina=None):
    prendas, zonas = prendas or {}, zonas or {}
    especialidades, tipos_maquina = especialidades or {}, tipos_maquina or {}
    partes = [f"WA {bonito(w['tel'])}"] if w.get("tel") else []
    if w.get("tipo"):
        partes.append(nombre_tipo(w["tipo"], boton=True))
    t = w.get("tipo")
    if t in ("clientes", "talleres") and "prenda" in w:
        partes.append(prendas.get(w["prenda"], "Todas las prendas") if w["prenda"] else "Todas las prendas")
    if t in ("maquinistas", "personal") and "especialidad" in w:
        partes.append(especialidades.get(w["especialidad"], "Cualquier oficio") if w["especialidad"] else "Cualquier oficio")
    if t == "maquinas" and "tipo_maquina" in w:
        partes.append(tipos_maquina.get(w["tipo_maquina"], "Cualquier maquina") if w["tipo_maquina"] else "Cualquier maquina")
    if t == "maquinas" and "marca" in w:
        partes.append(w["marca"] if w["marca"] else "Cualquier marca")
    if "zona" in w:
        partes.append(zonas.get(w["zona"], "Todo Lima") if w["zona"] else "Todo Lima")
    if w.get("cantidad"):
        partes.append(f"{w['cantidad']} leads")
    return " › ".join(partes)


def mensaje_whatsapp(w, items, prendas=None, zonas=None, especialidades=None, tipos_maquina=None):
    prendas, zonas = prendas or {}, zonas or {}
    especialidades, tipos_maquina = especialidades or {}, tipos_maquina or {}
    que = nombre_tipo(w["tipo"])
    t = w.get("tipo")
    if t in ("clientes", "talleres") and w.get("prenda"):
        que += f" de {prendas.get(w['prenda'], w['prenda']).lower()}"
    if t in ("maquinistas", "personal") and w.get("especialidad"):
        que = f"{que} ({especialidades.get(w['especialidad'], w['especialidad']).lower()})"
    if t == "maquinas" and w.get("tipo_maquina"):
        que = f"{tipos_maquina.get(w['tipo_maquina'], w['tipo_maquina']).lower()} en venta"
    if t == "maquinas" and w.get("marca"):
        que += f" marca {w['marca']}"
    donde = f" en {zonas.get(w['zona'], w['zona'])}" if w.get("zona") else ""
    lineas = [f"Hola, te comparto {len(items)} {que}{donde} en ChambaTex:", ""]
    for i, x in enumerate(items, 1):
        lineas += [f"{i}. {x['titulo']} - {x['lugar']}", x["url"], ""]
    lineas += ["Entra al enlace y escribeles desde ChambaTex.", "ChambaTex te conecta. Tu cierras el trato."]
    return "\n".join(lineas)


def leer_atajo(texto, prendas, zonas, especialidades=None, tipos_maquina=None):
    texto = str(texto or "")
    m = re.search(r"(?:\+?51[\s.\-]?)?9(?:[\s.\-]?\d){8}", texto)
    tel = normalizar_numero(m.group(0)) if m else ""
    if not tel:
        return {}
    resto = plano(texto[:m.start()] + " " + texto[m.end():])
    w = {"tel": tel, "tipo": "", "zona": "", "cantidad": 10}
    especialidades, tipos_maquina = especialidades or {}, tipos_maquina or {}
    # tipo
    if "maquina" in resto or "maquinaria" in resto:
        w["tipo"] = "maquinas"
    elif "personal" in resto:
        w["tipo"] = "personal"
    else:
        for palabra, clave in (("cliente", "clientes"), ("pedido", "clientes"), ("taller", "talleres"),
                               ("maquinist", "maquinistas"), ("costurer", "maquinistas")):
            if palabra in resto:
                w["tipo"] = clave
                break
    # zona
    for slug, nombre in sorted(zonas.items(), key=lambda z: -len(z[1])):
        if plano(nombre) in resto or slug.replace("-", " ") in resto:
            w["zona"] = slug
            break
    # prenda
    for slug, nombre in prendas.items():
        raiz = plano(nombre).split(" y ")[0]
        raiz = raiz[:-1] if raiz.endswith("s") and len(raiz) > 4 else raiz
        if raiz and raiz in resto:
            w["prenda"] = slug
            break
    # especialidad
    for slug, nombre in especialidades.items():
        n = plano(nombre)
        if n and n in resto:
            w["especialidad"] = slug
            break
    # tipo maquina
    for slug, nombre in tipos_maquina.items():
        n = plano(nombre)
        if n and n in resto:
            w["tipo_maquina"] = slug
            break
    numeros = [int(n) for n in re.findall(r"\b\d{1,2}\b", resto)]
    if numeros:
        w["cantidad"] = max(1, min(numeros[-1], MAX_POR_ENVIO))
    return w
