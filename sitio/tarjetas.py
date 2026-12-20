"""Cards de «Para ti» (Percy 14-12-2026: «mejora los avisos que recomendamos, colócale cards»).

Viste los items que ya eligió y ordenó sitio/novedades.py: dibujo, título limpio, datos en corto y por qué le sirve.
SIN la foto del anuncio: medido el 14-12-2026, 3 de cada 4 son capturas de texto que recortadas no se entienden, y
algunas muestran nombres o celulares. La foto completa sigue en el detalle.
Solo corre al abrir la página: la campanita y los avisos al celular cuentan sin pasar por aquí.
"""
import re
import unicodedata

VISIBLES = 6  # el resto va en «Ver N más»: en el celular 20 cards seguidas tapaban todo lo demás
_VER = {"clientes": "Ver pedido", "chambas": "Ver chamba", "compradores": "Ver qué busca", "ofertas": "Ver servicio"}
# Dibujo según la prenda o el oficio (templates/sitio/_rec_dibujo.html). Gana lo primero que se NOMBRA en el texto.
_DIBUJOS = {k: re.compile(p) for k, p in {
    "vestido": r"\bvestid|\bfalda|\bblus", "short": r"\bshort|\bbermud|\bboxer", "jean": r"\bjean|\bpantal|\bjogger|\bdenim|\bbuzo|\blegg",
    "polera": r"\bpoler|\bhood", "casaca": r"\bcasac|\bchomp|\bchaquet", "camisa": r"\bcamis(?!et)|\buniform", "boton": r"\bojal|\bboton",
    "bordado": r"\bborda|\bestamp|\bdtf\b|\bsublim", "corte": r"\bcorte\b|\bcortad|\btizad|\btendid", "polo": r"\bpolo|\bcamiset|\bbebe",
}.items()}
_DIBUJO_OFICIO = {"cortador": "corte", "bordador": "bordado", "planchador": "plancha"}  # los demás: máquina de coser


def titulo_limpio(texto, zona=None):
    """El título del anuncio sin gritos, emojis, asteriscos ni «(oculto)», y sin la zona al final (ya va en los datos)."""
    from .templatetags.chambatex import sin_gritos
    t = unicodedata.normalize("NFKC", texto or "").replace("...", "…")  # «𝗕𝗨𝗦𝗖𝗢» (negrita de Facebook) → «BUSCO»
    t = re.sub(r"\(oculto\)|[*_~•\u20e3\u25a0-\u25ff]+", " ", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -–·|,.:;")
    t = re.sub(r"^(?:(?:hola|buen[oa]s?(?: (?:d[ií]as|tardes|noches))?|amig[oa]s|grupo)\b[\s,.!:]*)+", "", t, flags=re.I)  # saludos
    t = re.sub(r"\s+(?:wh?ah?ts?app|wsp|wasap|informes|info)$", "", t, flags=re.I)  # quedó colgado al quitar el número
    t = re.sub(r"(?:[\s,]+(?:en|de|del|la|el|los|las|para|con|por|y|a|un|una|v|su|mi))+\s*(?:…|\.{3})$", "…", t, flags=re.I)
    t = sin_gritos(t)
    if zona:
        corto = re.sub(rf"\s+en\s+{re.escape(zona.nombre)}\s*[.…]*$", "", t, flags=re.I)
        if len(corto) >= 12:
            t = corto
        t = re.sub(rf"\b{re.escape(zona.nombre)}\b", zona.nombre, t, flags=re.I)  # «gamarra» → «Gamarra»
    return t[:1].upper() + t[1:] if any(c.isalpha() for c in t) else "Aviso sin título"


def _dibujo(clave, texto, oficio=""):
    from .recomendar import plano
    if clave == "chambas":
        return _DIBUJO_OFICIO.get(oficio, "recta")
    if clave == "compradores":
        return "tienda"
    t = plano(texto)
    halladas = [(m.start(), k) for k, rx in _DIBUJOS.items() if (m := rx.search(t))]
    return min(halladas)[1] if halladas else "recta"  # neutro: no afirma una prenda que no es


def _card_pedido(item):
    p = item["obj"]
    prendas = ", ".join(p.lista_prendas).replace("/", " o ")
    n, regalo, datos = p.n_contactos, "", []
    if not p.cantidad:
        datos.append(("ph-stack", "No dijo cuántas"))
    if item["mio"]:
        datos.append(("ph-check-circle", "Ya le escribiste"))
    elif item["gratis"]:
        regalo = "Gratis: nadie de ChambaTex le escribió"
    elif n:
        datos.append(("ph-users-three", f"{n} de {p.MAX_TALLERES} talleres ya le escribi{'eron' if n != 1 else 'ó'}"))
    else:
        datos.append(("ph-users-three", "Nadie de ChambaTex le escribió aún"))
    return {"titulo": f"{p.cantidad:,} {prendas}" if p.cantidad else prendas[:1].upper() + prendas[1:],
            "dibujo": _dibujo("clientes", prendas), "datos": datos, "regalo": regalo,
            "zona": p.zona.nombre if p.zona_id else "", "prefijo": "Busca taller para"}


def _card_aviso(clave, a, nombres_oficio, mis_oficios):
    from . import recomendar
    zona, datos, oficios = recomendar.zona_de(a), [], []
    if a.precio:
        datos.append(("ph-money", f"{'Hasta ' if clave == 'compradores' else ''}S/ {a.precio:,.2f}"))
    elif a.pago:
        datos.append(("ph-money", a.pago))
    if clave == "chambas":  # sus oficios primero
        oficios = sorted((o for o in recomendar.oficios_de_aviso(a) if o in nombres_oficio), key=lambda o: (o not in mis_oficios, o))
        if len(mis_oficios) == 1:  # el suyo ya lo dice el título de la sección: solo lo que se suma
            otros = [nombres_oficio[o] for o in oficios if o not in mis_oficios]
            datos += [("ph-wrench", "También: " + ", ".join(otros[:2]))] if otros else []
        else:
            datos += [("ph-wrench", nombres_oficio[o]) for o in oficios]
    titulo = titulo_limpio(a.titulo, zona)
    return {"titulo": titulo, "dibujo": _dibujo(clave, titulo, oficios[0] if oficios else ""),
            "datos": datos[:2], "zona": _zona(zona, a.titulo)}


def _zona(zona, texto):
    """El anuncio dice «en La Victoria» y la zona es Gamarra: se ponen las dos, si no parece un error."""
    if not zona:
        return ""
    return "Gamarra, La Victoria" if zona.nombre == "Gamarra" and "la victoria" in texto.lower() else zona.nombre


def vestir(secciones, perfil=None):
    """Agrega «card» a cada item y separa los primeros VISIBLES del resto. Sin consultas por aviso."""
    from . import recomendar
    for s in secciones:
        clave = s["clave"]
        if clave not in _VER:
            continue
        nombres, mis = {}, set()
        if clave == "chambas":
            from directorio.models import Especialidad
            nombres, mis = dict(Especialidad.objects.values_list("slug", "nombre")), s["mis"] if "mis" in s else recomendar.oficios_de_perfil(perfil)
        for i in s["items"]:
            de_grupo = i.get("pedido_de_grupo")
            card = _card_pedido(i) if de_grupo else _card_aviso(clave, i["obj"], nombres, mis)
            if clave == "clientes" and not de_grupo:
                card["datos"].append(("ph-storefront", "Publicado en ChambaTex"))
                if i["mio"]:
                    card["datos"].append(("ph-check-circle", "Ya le escribiste"))
            if i.get("general"):  # busca gente sin decir el oficio: que lo pregunte antes de ir
                card["datos"] = [*card["datos"][:1], ("ph-wrench", i.get("falta") or "No dice qué oficio")]
            elif i.get("ofrece"):
                card["datos"] = [*card["datos"][:1], ("ph-wrench", "Ofrece: " + ", ".join(i["ofrece"][:2]).lower())]
            i["card"] = {**card, "cerca": {2: "Tu zona", 1: "Cerca de ti"}.get(i.get("cerca"), ""), "ver": _VER[clave],
                         "id": f"rec-{'pedido' if de_grupo else 'aviso'}-{i['obj'].pk}"}
        s["primeras"], s["resto"] = s["items"][:VISIBLES], s["items"][VISIBLES:]
    return secciones
