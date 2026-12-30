"""Exporta fichas y pedidos a JSON a partir de los avisos guardados.

Los archivos de salida contienen celulares y deben quedarse en la PC.
"""
import argparse
import difflib
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from telefonos_fotos import celulares_en

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
AVISOS = DATOS / "avisos.jsonl"
MINIATURAS = DATOS / "miniaturas"
SALIDA = DATOS / "leads.json"
PEDIDOS = DATOS / "pedidos_clientes.json"
CONFIG_AVISOS = RAIZ / "config.json"
PROVEEDORES = RAIZ


def _argumentos(argv=None, defaults=None):
    """Las opciones explícitas prevalecen sobre el entorno y los valores por defecto."""
    defaults = defaults or {}
    parser = argparse.ArgumentParser(description=__doc__)
    opciones = (
        ("avisos-jsonl", "CHAMBATEX_AVISOS_JSONL", DATOS / "avisos.jsonl", "Archivo JSONL de avisos"),
        ("directorio-modulo", "CHAMBATEX_CENTRAL_DIR", RAIZ / "directorio.py", "Ruta al módulo directorio.py"),
        ("miniaturas-dir", "CHAMBATEX_MINIATURAS_DIR", None, "Carpeta de miniaturas"),
        ("salida", "CHAMBATEX_SALIDA_JSON", DATOS / "leads.json", "JSON de fichas"),
        ("salida-pedidos", "CHAMBATEX_SALIDA_PEDIDOS_JSON", DATOS / "pedidos_clientes.json", "JSON de pedidos"),
        ("config-avisos", "CHAMBATEX_CONFIG_AVISOS_JSON", None, "JSON de configuración de avisos"),
        ("proveedores-dir", "CHAMBATEX_PROVEEDORES_DIR", None, "Carpeta opcional con proveedores.py y detalles.py"),
    )
    for nombre, variable, ruta, ayuda in opciones:
        defecto = os.environ.get(variable) or defaults.get(nombre) or ruta
        parser.add_argument(f"--{nombre}", type=Path, default=defecto, help=f"{ayuda} ({variable})")
    args = parser.parse_args(argv)
    args.avisos_jsonl = args.avisos_jsonl.resolve()
    carpeta_avisos = args.avisos_jsonl.parent
    fuente = _raiz_avisos(args.avisos_jsonl)
    args.miniaturas_dir = args.miniaturas_dir or carpeta_avisos / "miniaturas"
    args.config_avisos = args.config_avisos or fuente / "config.json"
    args.proveedores_dir = args.proveedores_dir or fuente
    if args.directorio_modulo.is_dir():
        args.directorio_modulo /= "directorio.py"
    return args


def _raiz_avisos(ruta):
    carpeta = ruta.parent
    return carpeta.parent if carpeta.name == "datos" else carpeta


def _cargar_modulo(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _cargar_directorio(ruta):
    ruta = ruta.resolve()
    sys.path.insert(0, str(ruta.parent))
    try:
        modulo = _cargar_modulo("directorio_exportacion", ruta)
    finally:
        sys.path.pop(0)
    # El directorio existente consulta estas rutas al armar las fichas.
    for nombre, valor in (
        ("AVISOS_JSONL", AVISOS),
        ("MINIATURAS", MINIATURAS),
        ("CONFIG_AVISOS", CONFIG_AVISOS),
        ("DESCARTES", _raiz_avisos(AVISOS) / "logs" / "descartes_grupos.log"),
    ):
        if hasattr(modulo, nombre):
            setattr(modulo, nombre, valor)
    return modulo


# Solo publicaciones públicas que cualquiera puede abrir: posts de grupos de Facebook y videos de TikTok.
# Nunca invitaciones a grupos de WhatsApp (son privados) ni chats.
ENLACE_OK = re.compile(r"^https://(www\.)?(facebook\.com/groups/[\w.\-]+/posts/\d+/?|tiktok\.com/@[\w.\-]+/video/\d+)$")
# Percy 28-11-2026: las máquinas de Facebook Marketplace no traen celular (Facebook lo oculta): el enlace al artículo
# es su ÚNICO contacto. Vale solo en los anuncios de las fichas (no en pedidos ni avisos de personal).
ENLACE_MARKETPLACE = re.compile(r"^https://(www\.)?facebook\.com/marketplace/item/\d+/?$")

# ============================================================
# PATRONES DE CLASIFICACIÓN — reglas de negocio para clasificar
# cada publicación como taller, persona, maquinista, servicio, etc.
# ESTAS EXPRECIONES REGULARES SON LÓGICA DEL SISTEMA, no datos de cuenta.
# No hardcodean IDs, usuarios, URLs ni tokens — esos van en config/registro_cuentas.
# ============================================================

# Percy 19-11-2026: persona OFRECE mano de obra (recta, remalle, etc.)
# Quien CONTRATA no entra: detectado por RE_CONTRATA abajo.
RE_OFRECE_TRABAJO = re.compile(
    r"\b(soy|me ofrezco|busco trabajo|buscando trabajo|disponible|tengo experiencia"
    r"|OFRECE)", re.I)

# Percy 19-11-2026: texto que contrata/contratación (quien ofrece empleo no entra)
RE_CONTRATA = re.compile(
    r"\b(se necesita|se requiere|se rekiere|necesito|requiero"
    r"|busco (costurer|remallador|operari|personal|maquinist|ayudante|cuellero)\w*"
    r"|buscamos|contratamos|se busca|vacantes?)\b", re.I)

# Percy 19-11-2026: postula/quiere trabajar
RE_POSTULANTE = re.compile(
    r"\b(busco|buscando|quiero|deseo) (laborar|trabajar|empleo|chamba)\b"
    r"|\bme ofrezco\b", re.I)

# Percy 19-11-2026: detecta si el texto habla como TALLER (empresa/nosotros contamos con...)
RE_HABLA_TALLER = re.compile(
    r"\b(taller\w*|empresa|somos|contamos con|tenemos|hacemos|asemos|realizamos"
    r"|brindamos|ofrecemos|atendemos|nuestr[oa]s?|personal calificado"
    r"|por mayor|\d+ (maquinas|makinas)|galeria|stand|puesto|local"
    r"|nos encontramos|estamos en|gamarra|servicios?|se brinda|se hace|se realiza"
    r"|cuento con|tengo (mi |una |mis )?(maquina\w*|recta|remall\w*|recubr\w*|tapeter\w*))\b")

# Percy 19-11-2026: detecta si el texto habla como PERSONA (individual)
RE_HABLA_PERSONA = re.compile(
    r"\b(soy|me ofrezco|se manejar|manejo|busco (trabajo|chamba|empleo)"
    r"|estoy libre|voy de apoyo|desemplead\w*|destajo|destajer\w*"
    r"|por operaciones|a domicilio|mi nombre es"
    r"|experiencia (en|base en) (recta|remall\w*|recubr\w*|tapet\w*|costura))\b")

# Percy 01-12-2026: solo estos servicios los puede dar una persona que sabe la máquina (sin tenerla)
SERVICIO_A_MAQUINA = {"Remalle": "Remalladora", "Recubierto": "Recubridora", "Tapetera / collareta": "Tapetera"}

# Percy 01-12-2026: oficios que se deducen solo del texto (sin máquina nombrada)
# -> especialidad de ChambaTex (slug), no depende de máquinas en el anuncio
OFICIOS_SIN_MAQUINA = [(re.compile(r"\b(habilitad\w*|ayudant\w*)\b", re.I), "ayudante-de-costura")]


_FUERA_DE_PERU = None
_GRUPOS_BLOQUEADOS = None


def _fuera_de_peru(texto: str, contexto: str = "") -> str:
    """Usa el filtro opcional de proveedores: 'si', 'otra ciudad' o ''."""
    global _FUERA_DE_PERU
    if _FUERA_DE_PERU is None:
        previos = {nombre: sys.modules.get(nombre) for nombre in ("detalles", "proveedores")}
        try:
            detalles = PROVEEDORES / "detalles.py"
            if detalles.is_file():
                _cargar_modulo("detalles", detalles)
            _FUERA_DE_PERU = _cargar_modulo("proveedores", PROVEEDORES / "proveedores.py").fuera_de_peru
        except Exception:
            _FUERA_DE_PERU = lambda _t: ""
        finally:
            for nombre, modulo in previos.items():
                if modulo is None:
                    sys.modules.pop(nombre, None)
                else:
                    sys.modules[nombre] = modulo
    try:
        return _FUERA_DE_PERU(f"{texto or ''} {contexto or ''}")
    except Exception:
        return ""


def _grupo_bloqueado(aviso: dict) -> bool:
    """Grupos de Facebook marcados fuera de Perú en la configuración de avisos."""
    global _GRUPOS_BLOQUEADOS
    if _GRUPOS_BLOQUEADOS is None:
        ids = set()
        try:
            cfg = json.loads(CONFIG_AVISOS.read_text(encoding="utf-8-sig"))
            for g in (cfg.get("busqueda") or {}).get("facebook_grupos_inactivos") or []:
                motivo = (g.get("motivo") or "").lower()
                gid = str(g.get("id") or "").strip()
                if gid and ("fuera de lima" in motivo or "fuera de per" in motivo or "argentina" in motivo):
                    ids.add(gid.lower())
        except Exception:
            ids = set()
        _GRUPOS_BLOQUEADOS = ids
    gid = str(aviso.get("grupo_id") or "").strip().lower()
    if gid and gid in _GRUPOS_BLOQUEADOS:
        return True
    fuente_url = str(aviso.get("fuente_url") or aviso.get("url") or "")
    m = re.search(r"/groups/([\w.\-]+)", fuente_url)
    return bool(m and m.group(1).lower() in _GRUPOS_BLOQUEADOS)


def _plano(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def quien_ofrece(textos: list[str]) -> str:
    """«taller», «persona» o «ambiguo» (las dos fichas) según cómo habla en sus anuncios de servicio."""
    textos = [_plano(t) for t in textos]
    taller = any(RE_HABLA_TALLER.search(t) for t in textos)
    persona = any(RE_HABLA_PERSONA.search(t) for t in textos)
    return "persona" if persona and not taller else "ambiguo" if persona else "taller"


CLIENTES = "Buscan taller (clientes)"
BUSCA_PERSONAL = "Buscan personal (posibles clientes)"


def _actividad(c, maximo=4):
    """Cuántos anuncios distintos, el último (solo fecha), en qué redes y los enlaces públicos (con su texto)."""
    redes = sorted({a.get("red") for a in c.get("avisos", []) if a.get("red")})
    return {"anuncios": len(c.get("avisos", [])), "ultimo": (c.get("ultima") or "")[:10], "redes": redes,
            "enlaces": _enlaces(c, maximo)}


def _img(a):
    """Archivo de la foto del anuncio que guardó el buscador (datos/miniaturas), o ''.
    Claude 07-12-2026 (Percy: «deberían estar como antes, la foto del lead al inicio»): en avisos.jsonl `imagen` es el
    enlace de Facebook/TikTok, no la ruta local; el buscador nombra la miniatura con sha1(enlace del post)[:16]
    (o «whatsapp:<id>»), igual que directorio.py::_foto. Antes solo se aceptaba /avisos/miniaturas/…
    y ningún pedido traía foto."""
    im = (a.get("imagen") or "").split("?")[0]
    if im.startswith("/avisos/miniaturas/"):
        nombre = im.rsplit("/", 1)[-1]
        return nombre if (MINIATURAS / nombre).is_file() else ""
    base = f"whatsapp:{a.get('id', '')}" if a.get("red") == "whatsapp" else (a.get("url") or "")
    if not base:
        return ""
    clave = hashlib.sha1(base.split("?")[0].rstrip("/").encode("utf-8")).hexdigest()[:16]
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if (MINIATURAS / (clave + ext)).is_file():
            return clave + ext
    return ""


# Percy 25-11-2026 («esa ficha tiene 2 publicaciones y son distintas»): cuando un taller COMENTA en el post de un
# cliente («Se busca taller…»), el buscador le guarda el enlace y la foto de ESE post. La misma foto acababa como
# «su anuncio» en las fichas de todos los que comentaron (hasta 8). Foto o enlace que sale en 2+ fichas no es de
# nadie: se quita y queda solo su texto (su comentario) con la fecha. Se llena en main() antes de armar las fichas.
COMPARTIDOS: set[str] = set()


def _marcar_compartidos(d) -> int:
    """Fotos y enlaces que aparecen en 2 o más fichas distintas (posts ajenos donde comentaron varios)."""
    from collections import defaultdict
    duenos = defaultdict(set)
    for seccion in ("talleres", "servicios"):
        for t in d.get(seccion, []):
            for a in t.get("avisos", []):
                for clave in ((a.get("imagen") or "").split("?")[0], (a.get("url") or "").split("?")[0]):
                    if clave:
                        duenos[clave].add(t.get("clave"))
    COMPARTIDOS.clear()
    COMPARTIDOS.update(k for k, v in duenos.items() if len(v) > 1)
    return len(COMPARTIDOS)


# Cada máquina es un aviso. El límite de 4 anuncios por ficha dejaba máquinas fuera de la tienda.
MAX_MAQUINAS_POR_TIENDA = 40


# La hora que WhatsApp pinta sobre la foto; el OCR la deja al final («2:15 p.m.», «215 p.m.» o «259» tras el celular).
RE_HORA_FOTO = re.compile(r"\b\d{1,2}:\d{2}\b(\s*[ap]\.?\s?m\b\.?)?|\b\d{3,4}\s*[ap]\.?\s?m\b\.?|(?<=\d{9})\s+\d{3,4}\s*$", re.I)


def _palabras_anuncio(texto) -> set[str]:
    """Palabras del anuncio para saber si es el mismo; vacío si es muy corto para decidir (menos de 25 letras)."""
    post, _, afiche = (texto or "").partition("[Texto de la imagen]")
    # Antes del afiche a veces solo viene el nombre del grupo: no es parte del anuncio.
    texto = afiche if afiche and len(re.sub(r"\W", "", post)) < 25 else f"{post} {afiche}"
    palabras = re.findall(r"[a-z0-9]+", _plano(RE_HORA_FOTO.sub(" ", texto)))
    return set(palabras) if len("".join(palabras)) >= 25 else set()


def _mismo_anuncio(a: set[str], b: set[str]) -> bool:
    """Mismo texto, salvo erratas del OCR («SJL» / «SJLt»). Otro número (precio, modelo) u otra palabra = otro anuncio."""
    if not a or not b:
        return False

    def erratas(sobran, otras):
        return all(p.isalpha() and (len(p) == 1 or difflib.get_close_matches(p, [o for o in otras if o.isalpha()], 1, 0.8))
                   for p in sobran)
    return erratas(a - b, b - a) and erratas(b - a, a - b)


def _enlaces(c, maximo=4):
    """Los anuncios más recientes, como referencia: enlace público (FB/TikTok) y/o la foto del anuncio.
    Percy 23-12-2026: el mismo afiche republicado sale una vez (el más nuevo). WhatsApp lo guarda cada vez como otra
    foto, así que se compara el texto, como hacía firma_aviso() en Hipertex avisos.
    Percy 18-11-2026: «coloca el link de la publicación e imagen como referencia». De grupos de WhatsApp solo
    va la foto (el afiche), nunca un enlace al grupo."""
    vistos, textos, salida = set(), [], []
    for a in sorted(c.get("avisos", []), key=lambda a: a.get("fecha") or "", reverse=True):
        crudo_url, crudo_img = (a.get("url") or "").split("?")[0], (a.get("imagen") or "").split("?")[0]
        ajeno = crudo_url in COMPARTIDOS or crudo_img in COMPARTIDOS  # post de otro (comentó ahí)
        url = crudo_url if (ENLACE_OK.match(crudo_url) or ENLACE_MARKETPLACE.match(crudo_url)) and not ajeno else ""
        img = "" if ajeno else _img(a)
        # Un aviso de solo texto también debe llegar a la web; la URL privada sigue vacía.
        clave = url or img or (f"texto:{a.get('texto')}" if a.get("texto") else "")
        if not clave or clave in vistos:
            continue
        vistos.add(clave)
        palabras = _palabras_anuncio(a.get("texto"))
        if any(_mismo_anuncio(palabras, t) for t in textos):
            continue
        textos.append(palabras)
        # Percy 19-11-2026: fecha con hora y la descripción del post (ChambaTex oculta celulares y enlaces al importar)
        salida.append({"url": url, "red": a.get("red") or "", "fecha": (a.get("fecha") or "")[:16], "img": img,
                       "texto": (a.get("texto") or "")[:1500], "_id": a.get("id") or ""})
        if len(salida) >= maximo:
            break
    return salida


def _publicaciones_personal(avisos, maximo=6):
    """Cada «se necesita costurero…» por separado (ChambaTex lo vuelve un aviso que vence a los 14 días)."""
    vistos, salida = set(), []
    for a in sorted(avisos, key=lambda a: a.get("fecha") or "", reverse=True):
        texto = (a.get("texto") or "").strip()
        firma = _plano(texto)[:90]
        if not texto or firma in vistos or RE_POSTULANTE.search(texto):
            continue
        vistos.add(firma)
        url = (a.get("url") or "").split("?")[0]
        salida.append({"url": url if ENLACE_OK.match(url) else "", "red": a.get("red") or "",
                       "fecha": (a.get("fecha") or "")[:16], "img": _img(a), "texto": texto[:1500],
                       "id": a.get("id") or ""})
        if len(salida) >= maximo:
            break
    return salida


def _facebook_autor(a) -> dict:
    """Nombre y perfil de Facebook del autor del post, para escribirle por DM (Percy 19-11-2026). {} si no sirve."""
    perfil, nombre = (a.get("perfil") or "").split("?")[0].rstrip("/"), " ".join((a.get("autor") or "").split())
    if a.get("red") != "facebook" or not PERFIL_FB.match(perfil) or not nombre or RE_ANONIMO.search(nombre)             or RE_SEUDONIMO.match(nombre):
        return {}
    return {"perfil": perfil, "nombre": nombre[:80]}


# perfil de persona (id numérico o usuario); nunca grupos, páginas de posts ni enlaces raros
PERFIL_FB = re.compile(r"^https://www\.facebook\.com/(\d{5,20}|profile\.php\?id=\d{5,20}|(?![\w.]*\.php$)[A-Za-z0-9.]{5,50})$")  # igual que directorio/models.py
RE_ANONIMO = re.compile(r"an[oó]nim|participante|facebook user|usuario de facebook", re.I)
# Percy 01-12-2026: el «participante anónimo» de un grupo sale con seudónimo tipo «TaupeRadish2851» y un perfil distinto
# en cada post (no lleva a nadie) → sin botón de Facebook; se le contacta respondiendo en su publicación.
RE_SEUDONIMO = re.compile(r"^[A-Z][a-z]+[A-Z][a-z]+\d{1,5}$")


def _maquinistas(ya: set) -> list[dict]:
    """Personas que ofrecen su mano de obra en recta, remalle, recubierto… con celular para escribirles.
    Percy 19-11-2026: en Facebook casi nadie pone su número → sin celular también entran si se sabe su perfil de
    Facebook: la ficha muestra su nombre allí para que le manden un mensaje (DM).
    21-12-2026 (Percy): también entran leads tipo 'trabajador' (OFRECE trabajo) sin celular, si tienen
    texto que ofrezca trabajo y/o perfil Facebook o URL de post público."""
    personas = {}
    for linea in AVISOS.read_text(encoding="utf-8").splitlines():
        try:
            a = json.loads(linea)
        except ValueError:
            continue
        texto = a.get("texto") or ""
        tel = re.sub(r"\D", "", a.get("contacto") or "")[-9:]
        tel = tel if len(tel) == 9 and tel.startswith("9") else ""
        if not tel:
            # 21-12-2026: rescata el celular del propio texto (a veces viene en el post, no en "contacto").
            # No toma números que solo aparecen en comentarios de otros.
            origen = a.get("encontrado_en")
            propios, comentarios = _numeros_del_cliente(texto, es_mensaje=origen == "mensaje")
            candidatos = [n for n in propios if n not in comentarios]
            if candidatos:
                tel = candidatos[0]
        # No importar leads marcados fuera de Perú (grupos/país equivocado).
        if a.get("fuera_de_peru"):
            continue
        if _grupo_bloqueado(a):
            continue
        contexto = " ".join(str(a.get(k) or "") for k in ("fuente", "fuente_url", "distrito", "ubicacion"))
        if _fuera_de_peru(texto, contexto) in ("si", "otra ciudad"):
            continue
        fb = _facebook_autor(a)
        maquinas = [m.strip() for m in (a.get("maquinas") or "").split(",") if m.strip()]
        # Percy 01-12-2026: sin celular ni perfil (anónimo) también entra si trae el enlace a su post público
        post = (a.get("url") or "").split("?")[0]
        post = post if ENLACE_OK.match(post) else ""
        # 21-12-2026 (Percy): aceptar tipo 'trabajador' (OFRECE trabajo) como maquinista.
        # Quien CONTRATA no entra (RE_CONTRATA). La persona OFRECE su mano de obra.
        tipo_raw = a.get("tipo", "")
        es_trabajador = tipo_raw in ("trabajador", "ayudante")
        if not es_trabajador:
            continue
        # Filtrar si es anuncio de contratar (quien contrata no entra)
        if RE_CONTRATA.search(texto):
            continue
        # Condición de entrada: celular, perfil de Facebook o post público (uno de los tres).
        tiene_texto_oferta = bool(re.search(r"\b(soy|me ofrezco|busco trabajo|buscando trabajo|disponible|tengo experiencia|experiencia (en|base en))", texto, re.I))
        if not (tel or fb or post or tiene_texto_oferta):
            continue
        oficios = [slug for rx, slug in OFICIOS_SIN_MAQUINA if rx.search(texto)]
        if maquinas and RE_OFRECE_TRABAJO.search(texto):
            pass  # entra con máquinas nombradas
        elif oficios and (a.get("tipo") == "ayudante" or RE_OFRECE_TRABAJO.search(texto) or RE_POSTULANTE.search(texto)):
            pass  # entra con oficios sin máquina
        else:
            # 21-12-2026: si es tipo trabajador y tiene texto ofreciendo trabajo, entra aun sin oficios ni máquinas
            if es_trabajador and tiene_texto_oferta:
                pass
            else:
                continue
        autor = " ".join((a.get("autor") or "").split())
        clave = (f"tel:{tel}" if tel else "fb:" + fb["perfil"].rsplit("/", 1)[-1].replace("profile.php?id=", "") if fb
                 else f"anon:{autor}" if RE_SEUDONIMO.match(autor) else f"post:{post}")
        if clave in ya:  # ya tiene ficha de taller o servicio
            continue
        p = personas.setdefault(clave, {"clave": clave, "tel": tel, "zona": "", "maquinas": [], "avisos": [], "ultima": "",
                                        "facebook": {}, "oficios": []})
        p["oficios"] += [o for o in oficios if o not in p["oficios"]]
        p["facebook"] = p["facebook"] or fb
        p["zona"] = p["zona"] or a.get("distrito") or ""
        p["maquinas"] += [m for m in maquinas if m not in p["maquinas"]]
        fecha = (a.get("fecha_publicacion") or a.get("capturado") or "").replace("T", " ")
        # Percy 01-12-2026: también la foto del post (el importador la publica limpia: celulares difuminados, sin autor)
        p["avisos"].append({"url": a.get("url") or "", "red": a.get("red") or "", "fecha": fecha,
                            "imagen": a.get("imagen") or "", "texto": texto, "id": a.get("id") or ""})
        p["ultima"] = max(p["ultima"], fecha)
    salida = []
    for p in personas.values():
        fila = {"tipo": "maquinista", "clave": p["clave"], "tel": p["tel"], "zona": p["zona"], "prendas": [],
                "maquinas": p["maquinas"], "oficios": p["oficios"], "servicios": [], "busca_personal": False,
                "facebook": p["facebook"], **_actividad(p)}
        # 21-12-2026 (Percy): símbolo de WhatsApp para los leads que tienen número de celular.
        # ChambaTex muestra 📱 junto al teléfono para indicar que se puede escribir por WhatsApp,
        # usando la sesión configurada para publicar (monitor-scraping).
        if p["tel"]:
            fila["whatsapp"] = p["tel"]
        salida.append(fila)
    return salida





_PALABRA_NOMBRE = r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+"
_NOMBRE_COMENTARIO = rf"{_PALABRA_NOMBRE}(?:[ \t]+(?:(?:de|la|del)[ \t]+)*{_PALABRA_NOMBRE})+"
_EDAD_COMENTARIO = r"\d+[ \t]*(?:min|h|d|sem|días?)\b"
RE_CABECERA_POST = re.compile(
    rf"^\s*(?:(?:{_NOMBRE_COMENTARIO}|{_PALABRA_NOMBRE})\s+)?{_EDAD_COMENTARIO}(?:,[^·\n]{{0,160}})?\s*·\s*"
)
RE_COMENTARIO_POST = re.compile(
    rf"\b(?:(?i:Ver más respuestas)|{_NOMBRE_COMENTARIO}\s+{_EDAD_COMENTARIO}|\d{{1,2}}[ \t]?(?:min|h)\b)"
)
RE_COMENTARIO_AFICHE = re.compile(
    rf"\b(?:(?i:Más relevant\w*|Más recientes|Responder|Compartir|Comentar)\b|"
    rf"(?:{_NOMBRE_COMENTARIO}|{_PALABRA_NOMBRE})\s*[·•]\s*{_EDAD_COMENTARIO})"
)
RE_PIDE_TALLER = re.compile(r"\b(?:busco\b|busca\b|buscamos\b|necesit|solicit|requier|algún|alguien\b)", re.I)


def _partes_publicacion(texto) -> tuple[str, str, str, str]:
    """Separa lo que escribió el cliente de los comentarios: (post, sus comentarios, afiche, sus comentarios)."""
    texto = re.sub(r"^\s*[^·\n]+? publicó en [^·]+·\s*", "", texto, count=1, flags=re.I)
    post, _, afiche = texto.partition("[Texto de la imagen]")
    post = RE_CABECERA_POST.sub("", post, count=1)
    comentario_post = RE_COMENTARIO_POST.search(post)
    comentario_afiche = RE_COMENTARIO_AFICHE.search(afiche)
    corte_post = comentario_post.start() if comentario_post else len(post)
    corte_afiche = comentario_afiche.start() if comentario_afiche else len(afiche)
    return post[:corte_post], post[corte_post:], afiche[:corte_afiche], afiche[corte_afiche:]


RE_CIFRA_PEDIDO = re.compile(r"(\d[\d.,]*)\s*(mil\b)?\s*(docenas?\b)?\s*([a-zñ]*)", re.I)
_CIFRA_ES_TOTAL = {"", "unidades", "unid", "und", "uds", "u", "prendas", "piezas", "pzas"}
_MILES = {"un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
          "diez": 10, "quince": 15, "veinte": 20}
RE_MILES_TEXTO = re.compile(
    rf"\b(?:(\d{{1,3}}|{'|'.join(_MILES)})\s*)?mil\s+(?:de\s+)?"
    r"(?:unidades|prendas|piezas|polos?|poleras?|buzos?|casacas?|pantalon(?:es)?|jeans?|vestidos?|camisas?|blusas?|"
    r"uniformes?|shor\w*|leg+ins?|boxers?|conjuntos?|tops?|faldas?|mandiles)\b", re.I)


def _unidades_pedido(campo, texto="", es_mensaje=False) -> int | None:
    """Prendas del pedido. «10 mil polos» son 10000 y «100 docenas» 1200 (Percy 21-12-2026: la ficha mostraba 10).
    Prendas distintas se suman. Si la cifra es por modelo se muestra esa, que es lo mínimo. Sin cifra en el campo
    se busca «dos mil polos» en lo que escribió el cliente, nunca en los comentarios."""
    totales, por_prenda = [0], {}
    for cifra, mil, docena, prenda in RE_CIFRA_PEDIDO.findall(campo or ""):
        cifra = cifra.rstrip(".,")
        if mil and re.fullmatch(r"\d+[.,]\d{1,2}", cifra):
            n = float(cifra.replace(",", "."))
        else:
            n = int(re.sub(r"\D", "", cifra))
        n = round(n * (1000 if mil else 1) * (12 if docena else 1))
        prenda = prenda.lower()
        if docena or prenda in _CIFRA_ES_TOTAL:
            totales.append(n)
        else:
            por_prenda[prenda] = max(por_prenda.get(prenda, 0), n)
    total = max(*totales, sum(por_prenda.values()))
    if not total:
        post, _, afiche, _ = (texto, "", "", "") if es_mensaje else _partes_publicacion(texto)
        m = RE_MILES_TEXTO.search(post) or RE_MILES_TEXTO.search(afiche)
        if m:
            n = (m.group(1) or "un").lower()
            total = (int(n) if n.isdigit() else _MILES[n]) * 1000
    return total if 0 < total < 1_000_000 else None


def _numeros_del_cliente(texto, es_mensaje=False) -> tuple[list[str], set[str]]:
    numeros = celulares_en
    if es_mensaje:
        return numeros(texto), set()

    post, comentarios_post, afiche, comentarios_afiche = _partes_publicacion(texto)
    comentarios = set(numeros(comentarios_post)) | set(numeros(comentarios_afiche))
    propios = numeros(post) or numeros(afiche)
    return [n for n in propios if n not in comentarios], comentarios


def _tel_del_cliente(a, contacto, de_otro_tipo, pedidos_por_tel) -> str:
    origen = a.get("encontrado_en")
    if origen not in ("publicacion", "mensaje"):
        return ""
    texto = a.get("texto") or ""
    pide = bool(RE_PIDE_TALLER.search(texto))
    propios, comentarios = _numeros_del_cliente(texto, es_mensaje=origen == "mensaje")
    if propios:  # si puso dos números, el primero
        tel = propios[0]
        # mismo número en otro tipo no basta: puede ser la misma persona; solo bloquea si no hay señal de pedido ni contacto propio
        return "" if tel in de_otro_tipo and not pide and not contacto else tel
    if contacto in comentarios or (contacto in de_otro_tipo and not pide and not contacto) or len(pedidos_por_tel.get(contacto, ())) > 3:
        return ""
    return contacto


def _detector_distrito():
    """El detector de distritos del buscador, o None si no se puede cargar."""
    try:
        modulo = _cargar_modulo("avisos_buscador", _raiz_avisos(AVISOS) / "avisos.py")
        ajustes = json.loads(CONFIG_AVISOS.read_text(encoding="utf-8-sig"))
        distritos = ajustes.get("distritos") or []
    except (ImportError, OSError, ValueError):
        return None
    return (lambda texto: modulo.distrito_en(texto, distritos)) if distritos else None


def _distrito_del_cliente(a, detectar) -> str:
    """Distrito del pedido. Percy 21-12-2026: el cliente pedía «cono sur» y salía San Juan de Lurigancho, que lo puso un
    taller en los comentarios. Si solo lo nombra un comentario, vale el que escribió el cliente o ninguno."""
    distrito = a.get("distrito") or ""
    if not distrito or not detectar or a.get("encontrado_en") != "publicacion":
        return distrito
    post, comentarios_post, afiche, comentarios_afiche = _partes_publicacion(
        re.sub(r"([^\W\d_])\1{2,}", r"\1", a.get("texto") or ""))  # «GAMARRAAAA» también es Gamarra
    propio = detectar(post) or detectar(afiche)
    if propio:
        return propio
    comentarios = f"{comentarios_post}\n{comentarios_afiche}"
    return "" if comentarios.strip() and detectar(comentarios) else distrito


def _leer_fotos(nombres) -> dict[str, str]:
    """{foto: celular escrito en ella}. Usa el entorno local con Pillow y OCR."""
    nombres = [n for n in dict.fromkeys(nombres) if n]
    python = RAIZ / ".venv" / "Scripts" / "python.exe"
    if not nombres or not python.is_file():
        return {}
    try:
        r = subprocess.run([str(python), str(RAIZ / "scripts" / "telefonos_fotos.py"), str(MINIATURAS),
                            str(SALIDA.parent / "telefonos_fotos.json")],
                           input="\n".join(nombres), capture_output=True, encoding="utf-8", timeout=300)
        return json.loads(r.stdout) if r.returncode == 0 else {}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def _completar_pedidos(pedidos) -> int:
    """Pedidos sin número en el texto: el que el cliente puso en su foto. Quita los datos internos de cada fila."""
    fotos = _leer_fotos([p["imagen"] for p in pedidos if not p["tel"]])
    n = 0
    for p in pedidos:
        ajenos = p.pop("_ajenos", set())
        tel = "" if p["tel"] else fotos.get(p["imagen"], "")
        if tel and tel not in ajenos:
            p["tel"], n = tel, n + 1
    return n


def _completar_fichas(filas) -> int:
    """Fichas sin número: el que su dueño escribió en el texto (aunque separado: «9 8 7…») o en la foto de SU
    publicación. Una foto que llegó por un comentario es de otra persona y no cuenta."""
    propias, de_cliente = set(), set()
    for linea in AVISOS.read_text(encoding="utf-8").splitlines():
        try:
            a = json.loads(linea)
        except ValueError:
            continue
        if a.get("encontrado_en") in ("publicacion", "mensaje", "marketplace"):
            propias.add(a.get("id"))
        if a.get("tipo") == "cliente":
            de_cliente.add(_img(a))
    n, pendientes = 0, []
    for f in filas:
        anuncios = (f.get("enlaces") or []) + (f.get("personal") or [])
        if not f.get("tel"):
            for a in anuncios:
                propios, _ = _numeros_del_cliente(a.get("texto"), es_mensaje=(a.get("_id") or a.get("id")) not in propias)
                if propios:
                    f["tel"], n = propios[0], n + 1
                    break
            else:
                fotos = [a["img"] for a in anuncios if a.get("img") and a["img"] not in de_cliente
                         and a["img"] not in COMPARTIDOS and (a.get("_id") or a.get("id")) in propias]
                if fotos:
                    pendientes.append((f, fotos))
        for a in f.get("enlaces") or []:
            a.pop("_id", None)
    pendientes.sort(key=lambda x: x[0].get("ultimo") or "", reverse=True)  # lo más nuevo se lee primero
    leidas = _leer_fotos([x for _, fotos in pendientes for x in fotos])
    for f, fotos in pendientes:
        tel = next((leidas[x] for x in fotos if x in leidas), "")
        if tel:
            f["tel"], n = tel, n + 1
    return n


def _pedidos_clientes() -> list[dict]:
    """Percy 25-11-2026: «serían todos los leads de clientes». Prendas, cantidad, distrito, fecha, enlace al post
    (si es de un grupo público) y WhatsApp. Nunca el texto ni el nombre. Percy 06-12-2026 («coloca la foto del
    lead»): también el archivo de la foto de SU post (solo publicación o mensaje, no comentarios ajenos); ChambaTex
    la publica solo tras OCR (celulares tapados) con subir_foto. El archivo se queda en la PC
    (datos/ está en .gitignore); `clave` solo sirve para no duplicar (ChambaTex guarda su huella HMAC)."""
    from datetime import datetime, timedelta, timezone as tz
    desde = (datetime.now(tz.utc) - timedelta(days=14)).isoformat()
    vistos = {}
    registros = []
    for linea in AVISOS.read_text(encoding="utf-8").splitlines():
        try:
            registros.append(json.loads(linea))
        except ValueError:
            continue
    # Si falta un celular propio en el texto, estas señales ayudan a descartar contactos dudosos.
    from collections import defaultdict
    def _tel(a):
        t = re.sub(r"\D", "", a.get("contacto") or "")[-9:]
        return t if len(t) == 9 and t.startswith("9") else ""
    de_otro_tipo, pedidos_por_tel = set(), defaultdict(set)
    detectar = _detector_distrito()
    for a in registros:
        t = _tel(a)
        if t and a.get("tipo") != "cliente":
            de_otro_tipo.add(t)
        elif t:
            pedidos_por_tel[t].add((a.get("url") or a.get("id") or "").split("?")[0])
    for a in registros:
        if a.get("tipo") != "cliente" or a.get("fuera_de_peru"):
            continue
        prendas = [p.strip().lower() for p in (a.get("prendas") or "").split(",") if p.strip()]
        fecha = a.get("fecha_publicacion") or a.get("capturado") or ""
        if not prendas or not fecha:
            continue  # sin prenda el resumen no le dice nada al taller
        try:
            if datetime.fromisoformat(fecha).astimezone(tz.utc).isoformat() < desde:
                continue
        except ValueError:
            continue
        clave = (a.get("url") or "").split("?")[0] or a.get("id") or ""
        if not clave:
            continue
        cantidad = _unidades_pedido(a.get("cantidad"), a.get("texto") or "", a.get("encontrado_en") == "mensaje")
        # Guardamos el enlace al post público y el WhatsApp, que solo el equipo ve en el detalle.
        url = (a.get("url") or "").split("?")[0]
        tel = _tel_del_cliente(a, _tel(a), de_otro_tipo, pedidos_por_tel)
        fila = {"clave": clave, "prendas": prendas[:4], "cantidad": cantidad,
                "distrito": _distrito_del_cliente(a, detectar), "fecha": fecha,
                "enlace": url if ENLACE_OK.match(url) else "", "tel": tel,
                # Percy 02-12-2026: escribirle por Messenger con el mensaje listo (como WhatsApp). Solo el autor del
                # post (no comentarios ajenos); ChambaTex nunca lo pone en el HTML: pasa por /contactar/
                "facebook": (_facebook_autor(a).get("perfil", "") if a.get("encontrado_en") == "publicacion" else ""),
                "imagen": _img(a) if a.get("encontrado_en") in ("publicacion", "mensaje") else "",
                # Percy 24-12-2026: el admin valida de dónde salió el lead (solo equipo, nunca visitantes)
                "origen": " · ".join(x for x in ((a.get("red") or "").capitalize(), (a.get("fuente") or "").strip()) if x),
                # números de comentarios o de quien ofrece servicio: no se toman de la foto
                "_ajenos": _numeros_del_cliente(a.get("texto") or "", a.get("encontrado_en") == "mensaje")[1]
                | (set() if RE_PIDE_TALLER.search(a.get("texto") or "") else de_otro_tipo)}
        previo = vistos.get(clave)
        if previo is None or fecha < previo["fecha"]:  # el mismo post leído varias veces: vale la primera vez
            if previo:
                for k in ("cantidad", "distrito", "enlace", "tel", "facebook", "imagen", "origen"):
                    fila[k] = fila[k] or previo[k]
                fila["_ajenos"] |= previo["_ajenos"]
            vistos[clave] = fila
    return list(vistos.values())


def _captado_marketplace(ruta=None) -> dict:
    """Enlace de Facebook Marketplace → cuándo lo captó el buscador por primera vez ('AAAA-MM-DD HH:MM')."""
    salida = {}
    try:
        lineas = (ruta or AVISOS).read_text(encoding="utf-8").splitlines()
    except OSError:
        return salida
    for linea in lineas:
        try:
            a = json.loads(linea)
        except ValueError:
            continue
        url = (a.get("url") or "").split("?")[0]
        cap = (a.get("capturado") or "")[:16].replace("T", " ")
        if "/marketplace/" in url and cap and (url not in salida or cap < salida[url]):
            salida[url] = cap
    return salida


def main(argv=None, *, defaults=None):
    global AVISOS, MINIATURAS, SALIDA, PEDIDOS, CONFIG_AVISOS, PROVEEDORES
    global _FUERA_DE_PERU, _GRUPOS_BLOQUEADOS
    args = _argumentos(argv, defaults)
    AVISOS = args.avisos_jsonl
    MINIATURAS = args.miniaturas_dir
    SALIDA = args.salida
    PEDIDOS = args.salida_pedidos
    CONFIG_AVISOS = args.config_avisos
    PROVEEDORES = args.proveedores_dir
    _FUERA_DE_PERU = _GRUPOS_BLOQUEADOS = None
    directorio = _cargar_directorio(args.directorio_modulo)

    pedidos = _pedidos_clientes()
    print(f"{_completar_pedidos(pedidos)} pedidos con el celular tomado de su foto")
    PEDIDOS.parent.mkdir(parents=True, exist_ok=True)
    PEDIDOS.write_text(json.dumps(pedidos, ensure_ascii=False), encoding="utf-8")
    print(f"{len(pedidos)} pedidos de clientes (resumen anónimo) a {PEDIDOS.name}")
    d = directorio._armar()
    print(f"{_marcar_compartidos(d)} fotos/enlaces de posts ajenos (comentarios): no se muestran como anuncio propio")
    filas, clientes = [], 0
    for t in d.get("talleres", []):
        cats = t.get("categorias") or []
        if cats and all(c == CLIENTES for c in cats):
            clientes += 1  # piden taller: son clientes, no tienen ficha
            continue
        # Percy 19-11-2026: «taller que da servicio» (ficha) ≠ «taller que busca personal» (aviso aparte).
        # La Central ya etiqueta cada publicación; antes se mezclaban todas en la ficha.
        de_servicio = [a for a in t.get("avisos", []) if a.get("categoria") not in (BUSCA_PERSONAL, CLIENTES)]
        de_personal = [a for a in t.get("avisos", []) if a.get("categoria") == BUSCA_PERSONAL]
        filas.append({"tipo": "taller", "clave": t.get("clave"), "tel": t.get("tel") or "", "zona": t.get("zona") or "",
                      "prendas": t.get("prendas") or [], "maquinas": t.get("maquinas") or [], "servicios": [],
                      "busca_personal": BUSCA_PERSONAL in cats, **_actividad(t),
                      "enlaces": _enlaces({"avisos": de_servicio}), "da_servicio": bool(de_servicio),
                      "personal": _publicaciones_personal(de_personal)})
    for s in d.get("servicios", []):
        textos = [a.get("texto") or "" for a in s.get("avisos", []) if a.get("tipo") == "servicio"]
        maq_persona = [SERVICIO_A_MAQUINA[x] for x in s.get("servicios") or [] if x in SERVICIO_A_MAQUINA]
        quien = quien_ofrece(textos) if textos and maq_persona else "taller"
        if quien != "taller":  # persona (o ambiguo): también es maquinista
            filas.append({"tipo": "maquinista", "clave": s.get("clave"), "tel": s.get("tel") or "", "zona": s.get("zona") or "",
                          "prendas": [], "maquinas": maq_persona + [m for m in s.get("maquinas") or [] if m not in maq_persona],
                          "servicios": [], "busca_personal": False, **_actividad(s)})
        if quien == "persona":
            continue
        filas.append({"tipo": "proveedor", "clave": s.get("clave"), "tel": s.get("tel") or "", "zona": s.get("zona") or "",
                      "prendas": [], "maquinas": s.get("maquinas") or [], "servicios": s.get("servicios") or [],
                      "busca_personal": False, **_actividad(s)})
    filas += _maquinistas({f["clave"] for f in filas if f.get("clave")})
    # Percy 19-11-2026: quien SOLO vende máquinas (sección Máquinas de la central) es una tienda de «Máquinas de coser».
    # Un taller o proveedor de servicios que vende una máquina suelta sigue con su ficha de siempre.
    ya = {f["clave"] for f in filas if f.get("clave")}
    tiendas = {}
    captado = _captado_marketplace()
    for m in d.get("maquinas", []):
        clave = m.get("clave")
        if not clave or clave in ya:
            continue
        if re.search(r"costurer|busco trabajo|se necesita|operari|me ofrezco", _plano(m.get("texto"))):
            continue  # persona que ofrece costura o aviso de empleo, no una tienda (council 19-11-2026)
        t = tiendas.setdefault(clave, {"clave": clave, "tel": m.get("tel") or "", "zona": m.get("zona") or "",
                                       "maquinas": [], "avisos": [], "ultima": ""})
        t["zona"] = t["zona"] or m.get("zona") or ""
        t["maquinas"] += [x for x in m.get("maquinas") or [] if x not in t["maquinas"]]
        t["avisos"].append(m)
        # Percy 29-11-2026: en Marketplace la publicación puede tener meses y seguir en venta; cuenta el día en que
        # el buscador la captó (la regla de 7 días de la carga no cambia). La tarjeta sigue mostrando la fecha de Facebook.
        t["ultima"] = max(t["ultima"], m.get("fecha") or "", captado.get((m.get("url") or "").split("?")[0], ""))
    for t in tiendas.values():
        filas.append({"tipo": "tienda", "clave": t["clave"], "tel": t["tel"], "zona": t["zona"], "prendas": [],
                      "maquinas": t["maquinas"], "servicios": [], "rubros": ["Máquinas de coser"],
                      "busca_personal": False, **_actividad(t, MAX_MAQUINAS_POR_TIENDA)})
    print(f"{_completar_fichas(filas)} fichas con el celular que estaba tapado en su texto o foto")
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(filas, ensure_ascii=False), encoding="utf-8")
    print(f"{len(filas)} fichas exportadas a {SALIDA} ({clientes} clientes omitidos)")


if __name__ == "__main__":
    main()
