"""Importa fichas «sin reclamar» desde datos/fuentes.json (ver scripts/exportar_fuentes.py).

- Guarda la huella del celular (para reclamar la ficha) y, desde el 18-11-2026 (pedido de Percy), el WhatsApp que
  la persona publicó en su anuncio, para escribirle desde la ficha (pasa por /contactar/, nunca va en el HTML).
- Copia la foto de cada anuncio (referencia) a media/anuncios/ en webp.
- No muestra el nombre de la persona: la ficha se titula «Taller de polos en SJL».
- Se puede correr varias veces: actualiza por clave y no duplica.
- La clave de origen (celular o perfil de red social) tampoco se guarda: solo su huella (`ref_privada`).
"""
import hashlib
import hmac
import json
import os
import re
from datetime import date, datetime, timedelta
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from cuentas.models import hash_celular, normalizar_celular
from directorio.models import PERFIL_FB, Especialidad, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, TipoMaquina, Zona

# Taller que «busca personal»: con qué especialidad, según las máquinas que menciona
MAQUINA_A_ESPECIALIDAD = {"recta": "rectista", "remalladora": "remalladora", "recubridora": "recubierto",
                          "tapetera": "tapetera-collareta", "collaretera": "tapetera-collareta",
                          "cortadora-vertical": "cortador", "cortadora-circular": "cortador",
                          "plancha-industrial": "planchador", "bordadora": "bordador"}


# participante anónimo de grupo de Facebook («TaupeRadish2851»): su perfil no lleva a nadie (01-12-2026)
SEUDONIMO_FB = re.compile(r"^[A-Z][a-z]+[A-Z][a-z]+\d{1,5}$")
ENLACE_OK = re.compile(r"^https://(www\.)?(facebook\.com/groups/[\w.\-]+/posts/\d+/?|tiktok\.com/@[\w.\-]+/video/\d+)$")
# Percy 28-11-2026: las máquinas de Facebook Marketplace no traen celular (Facebook lo oculta): el enlace al artículo
# es su ÚNICO contacto. Vale solo en los anuncios de las fichas (no en pedidos ni avisos de personal).
ENLACE_MARKETPLACE = re.compile(r"^https://(www\.)?facebook\.com/marketplace/item/\d+/?$")


def ref_privada(clave):
    """Huella HMAC de la clave de origen: sirve para no duplicar al reimportar sin guardar el celular ni el usuario."""
    return "hipertex:" + hmac.new(settings.HUELLA_KEY.encode(), clave.encode(), hashlib.sha256).hexdigest()[:40]


MINIATURAS = Path(os.environ.get("MINIATURAS_DIR") or Path(__file__).resolve().parents[4] / "monitor-scraping" / "datos" / "miniaturas")

# Texto del anuncio (Percy 19-11-2026: «usa la descripción para dar más información»). El celular nunca va en el
# HTML (CLAUDE.md, Ley 29733): se tapan series de 7+ dígitos, correos, enlaces y @usuarios; para escribirle está
# el botón de WhatsApp, que pasa por /contactar/.
_EMOJI = "\u2022\u2190-\u2bff\u2600-\u27bf\U0001f000-\U0001faff"
# council QA 19-11-2026: también «94728,4841», «994/183/843», «(994) 183 843»
RE_CELULAR = re.compile(r"(?:\+?\s?51[\s.,\-/()]*)?(?:\d[\s.,\-/()]{0,2}){6,}\d")
# celular cortado al final del post («…costurero 921 483») o tras «cel / whatsapp / llamar»
RE_CELULAR_CORTO = re.compile(r"(?:(?i:cel\w*|whats?app\w*|wsp|llam\w*|escrib\w* al|al)\s*:?\s*)9[\d\s.\-]{4,}\d|\b9\d{2}[\s.\-]?\d{2,3}\s*$")
# «mi nombre es Brenda Gutierrez», «me llamo…», «atte. Juan Pérez»
RE_PRESENTA = re.compile(r"((?i:mi nombre es|me llamo|les saluda|atte\.?|atentamente))\s+(?:[A-ZÁÉÍÓÚÑa-záéíóúñ][\wáéíóúñ]*\.?\s*){1,3}")
# precio de relleno de Marketplace pegado al final: «S/25 LA VICTORIA, LM VENDO…»
RE_MARKETPLACE = re.compile(r"\s*S/\s?\d+(?:[.,]\d+)?\s+[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ .]*,\s*LM\b.*$", re.S)
# personas: dónde viven no se publica (ya está el distrito en la ficha)
RE_VIVIENDA = re.compile(r"(?i:\bvivo (?:en|por|cerca)\b)[^.\n]{0,60}|#\s?\d{2,5}")
RE_CORREO = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
RE_ENLACE = re.compile(r"(?:https?://|www\.)\S+|\b\S+\.(?:com|pe|net|org|ly|me)(?:/\S*)?\b", re.I)
RE_USUARIO = re.compile(r"(?<![\w.])@[\w.]{2,}")
RE_SALTO = re.compile(rf"(?<![{_EMOJI}\s])\s+(?=[{_EMOJI}])")
# el buscador guarda el post sin emojis ni saltos: se rearman en cada frase («licra. Experiencia…», «! Se…»),
# tras el número oculto y antes de «WhatsApp:», «Cel:», «Dirección:»… (no corta «Av. Grau» ni «S/. 10»)
RE_FRASE = re.compile(r"(?:(?<=[a-záéíóúñ]{3}\.)|(?<=[!?])|(?<=\(oculto\)))\s+(?=[¡¿A-ZÁÉÍÓÚÑ0-9])")
RE_ETIQUETA = re.compile(r"\s+(?=(?:WhatsApp|Whatsapp|WSP|Wsp|Celular|Cel|Teléfono|Telefono|Telf|Informes|Dirección|"
                         r"Direccion|Ubicación|Ubicacion|Contacto|Horario|Pago|Sueldo)\s*:)")
OCULTO = "(oculto)"
# Facebook pega al post los comentarios con nombre («Lemus Carlos 17 min …», «Ver 2 respuestas») y la cabecera de
# grupos compartidos («Santi Quispe publicó en …»): igual que en las fotos (fotos_anuncio.py), se corta desde ahí.
_NOMBRE = r"(?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*\s+){2,4}"
RE_CORTE = re.compile(
    r"\[Texto de la imagen\]"  # OCR del afiche o captura: ya se ve en la foto (recortada) y trae nombres
    rf"|{_NOMBRE}(?:\d{{1,2}}\s?(?:min|h|d|días?|sem|s|a)\b|publicó en\b|compartió\b|·)"
    r"|\bVer (?:\d+ )?(?:respuestas?|comentarios?|más comentarios)\b|\bResponder\b|\bMe gusta\b|\bEscribe un comentario"
    r"|\brespuestas?\b|\bFotos de la publicación\b|\bTodos los comentarios\b|\bMás relevantes\b|\bAutor\b|\bpublicó en\b"
    r"|\b(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo), \d{1,2} de \w+ de \d{4}"
    # comentaristas: «Participante anónimo 726», «MellowTurtle2044», «Rene-0025 25 min» y la hora suelta del
    # comentario («… villa flores 19 min Algún número»); no corta «a 20 min de la estación» ni «cada 8 h»
    r"|\bParticipante anónimo\b|\b[A-Z][a-z]+[A-Z][a-z]+\d{2,5}\b|\b[\w\-]*\d\s+\d{1,2}\s?(?:min|h)\b"
    r"|(?<!\ba)(?<!\bde)(?<!\bcada)\s\d{1,2}\s?min\b"
    r"|(?<!\ba)(?<!\bde)(?<!\bcada)(?<!\blas)\s\d{1,2}\s?h\b(?=\s+[A-ZÁÉÍÓÚÑ¿¡]|\s*$)")


# Council privacidad 19-11-2026: nombres que quedaban. «Jesus Chavez Rafael ha publicado en ANUNCIOS DEL 5 DE …»
# (cabecera de grupo: se quita junto con el nombre del grupo en mayúsculas), «(Sr. Ernesto Espino)», el nombre pegado
# al número tapado («Angélica Gamarra C. (oculto)») y la firma suelta al final («… / Miguel Cabrera»).
_PALABRA = r"[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*\.?"
_NOMBRE_LARGO = rf"(?:{_PALABRA}\s+(?:(?:del|de|la|los)\s+)?){{1,5}}"
RE_PUBLICADO = re.compile(rf"{_NOMBRE_LARGO}(?:ha publicado|publicó|ha compartido|compartió) en\s+"
                          r"(?:[A-ZÁÉÍÓÚÑ0-9_\-–&/.,()]+(?:\s+|$))*")
RE_SENOR = re.compile(r"\(?\b(?:Sr|Sra|Srta|Sres|Señor|Señora|Señorita)\.?\s+(?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*\.?\s*){1,3}\)?")
_TITULO = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+"
RE_NOMBRE_ANTES = re.compile(rf"(?:{_TITULO}\s+){{1,3}}[A-ZÁÉÍÓÚÑ][a-záéíóúñ]*\.?\s*(?=\(oculto\))")
RE_NOMBRE_DESPUES = re.compile(rf"(?<=\(oculto\))[\s—–\-/]*(?:{_TITULO}\s?){{2,4}}(?=[\s—–\-/(]|$)")
RE_FIRMA = re.compile(rf"[\s/—–\-]+(?:{_TITULO}\s?){{2,4}}\.?$")
_LUGARES = None


def _lugar(fragmento):
    """¿El fragmento es un lugar («La Victoria», «Santa Anita»)? Entonces no es un nombre y se deja."""
    global _LUGARES
    if _LUGARES is None:
        try:
            _LUGARES = {plano(z) for z in Zona.objects.values_list("nombre", flat=True)}
        except Exception:  # sin BD (pruebas sueltas)
            _LUGARES = set()
        _LUGARES |= {"gamarra", "lima", "la victoria", "santa anita", "san juan", "cono norte", "cono sur", "cercado"}
    f = plano(fragmento)
    return any(l and l in f for l in _LUGARES)


def _sin_nombre(m):
    s = m.group(0)
    if re.search(r"\b[A-ZÁÉÍÓÚÑ]\.\s*$", s):  # termina en inicial («Angélica Gamarra C.»): es un nombre
        return " "
    return s if _lugar(s) else " "


def texto_anuncio(texto, maximo=900, persona=False):
    """Descripción del anuncio lista para publicar: sin comentarios ni nombres de terceros, sin celulares, correos,
    enlaces ni usuarios, y con saltos de línea rearmados (el buscador junta el post en una sola línea)."""
    t = re.sub(r"\s+", " ", str(texto or ""))
    pub = RE_PUBLICADO.search(t)
    while pub and pub.start() <= 2:  # cabecera al inicio: se quita y sigue el anuncio
        t = t[pub.end():]
        pub = RE_PUBLICADO.search(t)
    corte = RE_CORTE.search(t)
    if pub and (not corte or pub.start() < corte.start()):
        corte = pub  # «… Rosa del Aguila ha publicado en …» en medio: es otro post pegado
    if corte:
        t = t[:corte.start()]
    t = re.sub(r"^\s*\d{1,2}\s?(?:min|h|d|días?|sem)\b\s*·?", "", t)  # «1 día Escríbeme…»: resto de la cabecera
    t = RE_CORREO.sub(OCULTO, t)
    t = RE_ENLACE.sub(OCULTO, t)
    t = RE_USUARIO.sub(OCULTO, t)
    t = RE_MARKETPLACE.sub("", t)
    t = RE_CELULAR.sub(OCULTO, t)
    t = RE_CELULAR_CORTO.sub(OCULTO, t)
    t = RE_PRESENTA.sub(r"\1 (nombre oculto)", t)
    if persona:
        t = RE_VIVIENDA.sub(" ", t)
    t = RE_SENOR.sub(" ", t)
    t = RE_NOMBRE_ANTES.sub(_sin_nombre, t)
    t = RE_NOMBRE_DESPUES.sub(_sin_nombre, t)
    t = re.sub(r"[ \t]+", " ", t).strip()
    t = RE_FIRMA.sub(_sin_nombre, t)
    t = RE_SALTO.sub("\n", t)
    t = RE_FRASE.sub("\n", t)
    t = RE_ETIQUETA.sub("\n", t)
    t = re.sub(r"\n\s*", "\n", t).strip(" \n,;:-–·/")
    if "\n" in t:  # la última línea es solo un nombre («Percy D. Sequeiros», «Miguel Cabrera»), no un lugar
        resto, ultima = t.rsplit("\n", 1)
        if re.fullmatch(r"(?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*\.?\s?){1,4}", ultima.strip()) and not _lugar(ultima):
            t = resto.strip(" \n,;:-–·/")
    if len(re.sub(r"\(oculto\)|\W", "", t)) < 12:  # quedó casi nada útil
        return ""
    if len(t) > maximo:
        t = t[:maximo].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return t
FOTO_OK = re.compile(r"^[0-9a-f]{16}\.(jpe?g|png|webp)$")


_REHECHAS = {}
# 25-11-2026 (Percy: «demora en cargar»): en la nube, preguntar por cada foto tomaba 0.2 s × miles de fotos.
# Ahora se pide la lista de anuncios/ UNA vez (1.4 s para 1,700 fotos). None = aún no se pidió; False = no se pudo.
_PUBLICADAS = None


def foto_publicada(destino):
    """¿Ya está publicada? En el disco local se pregunta directo (es instantáneo); en Supabase, con la lista."""
    global _PUBLICADAS
    from django.core.files.storage import default_storage

    if not hasattr(default_storage, "listar"):
        return default_storage.exists(destino)
    if _PUBLICADAS is None:
        try:
            _PUBLICADAS = {f"anuncios/{n}" for n in default_storage.listar("anuncios")}
        except OSError as e:  # sin la lista se vuelve a preguntar foto por foto (lento, pero no se equivoca)
            print(f"  no se pudo listar las fotos de la web ({e}): se revisan una por una")
            _PUBLICADAS = False
    return destino in _PUBLICADAS if _PUBLICADAS is not False else default_storage.exists(destino)


def _anotar_publicada(destino, esta):
    if _PUBLICADAS:
        (_PUBLICADAS.add if esta else _PUBLICADAS.discard)(destino)


# 28-11-2026 (Percy: máquinas de Marketplace con foto de yates y motos): la foto se publica con el MISMO nombre
# aunque Hipertex la corrija después, y antes nunca se volvía a subir. Ahora se guarda la huella (md5) de cada foto
# publicada en datos/fotos_huellas_<bd>.json; si la foto local cambió, se vuelve a limpiar y subir. Una foto sin
# huella guardada (las publicadas antes de esto) se da por buena. Hipertex puede poner «rehacer» como huella para
# forzar que se rehaga en la próxima carga.
_HUELLAS = None


def _ruta_huellas():
    import sys
    # en las pruebas, al lado del MEDIA_ROOT temporal (config/settings.py): no ensucian datos/ real
    base = Path(settings.MEDIA_ROOT).parent if len(sys.argv) > 1 and sys.argv[1] == "test" else Path(settings.BASE_DIR) / "datos"
    return base / f"fotos_huellas_{_destino_bd()}.json"


def _huellas():
    global _HUELLAS
    if _HUELLAS is None:
        try:
            _HUELLAS = json.loads(_ruta_huellas().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _HUELLAS = {}
    return _HUELLAS


def _md5(ruta):
    return hashlib.md5(Path(ruta).read_bytes()).hexdigest()


def foto_cambio(nombre, carpeta=MINIATURAS):
    """¿La foto local es distinta de la que se publicó? (solo si hay huella guardada)."""
    previa = _huellas().get(nombre)
    origen = Path(carpeta) / nombre
    return bool(previa) and origen.is_file() and previa != _md5(origen)


def _anotar_huella(nombre, origen):
    try:
        _huellas()[nombre] = _md5(origen)
        ruta = _ruta_huellas()
        ruta.parent.mkdir(exist_ok=True)
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(_HUELLAS), encoding="utf-8")
        os.replace(tmp, ruta)
    except OSError:
        pass


def subir_foto(nombre, carpeta=MINIATURAS, cajas=None, rehacer=False):
    """Publica la foto del anuncio en media/anuncios/<nombre>.webp (640 px), ya limpia: sin el nombre del autor,
    sin comentarios de terceros y con los celulares difuminados (directorio/fotos_anuncio.py).
    `cajas` = resultado del OCR para esa foto; sin OCR no se publica (no se sabe qué muestra). Devuelve la ruta o ''."""
    from io import BytesIO

    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    from directorio.fotos_anuncio import limpiar

    if not FOTO_OK.match(nombre or ""):
        return ""
    destino = f"anuncios/{nombre.rsplit('.', 1)[0]}.webp"
    if destino in _REHECHAS:  # la misma foto en varias fichas: se limpia una sola vez por corrida
        return _REHECHAS[destino]
    origen = Path(carpeta) / nombre
    if foto_publicada(destino) and not rehacer and not foto_cambio(nombre, carpeta):
        return destino
    if not origen.is_file() or cajas is None:
        return ""
    try:
        im = limpiar(origen, cajas)
    except (OSError, ValueError):
        return ""
    if foto_publicada(destino):
        default_storage.delete(destino)
        _anotar_publicada(destino, False)
    if im is None:
        _REHECHAS[destino] = ""
        _anotar_huella(nombre, origen)
        return ""
    im.thumbnail((640, 640))
    buf = BytesIO()
    im.save(buf, "WEBP", quality=72, method=4)
    try:
        _REHECHAS[destino] = default_storage.save(destino, ContentFile(buf.getvalue()))
        _anotar_publicada(_REHECHAS[destino], True)
        _anotar_huella(nombre, origen)
    except OSError as e:  # 19-11-2026: un 400 de Supabase con UNA foto tumbaba toda la importación
        detalle = e.read()[:200].decode("utf-8", "replace") if hasattr(e, "read") else str(e)
        print(f"  foto {destino} no se subió: {detalle}")
        _REHECHAS[destino] = destino if default_storage.exists(destino) else ""
    return _REHECHAS[destino]


def ocr_pendientes(filas, carpeta=MINIATURAS, rehacer=False):
    """OCR de una sola pasada para todas las fotos que hay que publicar: {nombre: cajas}."""
    from directorio.fotos_anuncio import ocr_cajas

    nombres = {str((e or {}).get("img") or "") for f in filas for e in (f.get("enlaces") or [])[:4]}
    nombres = {n for n in nombres if FOTO_OK.match(n) and (Path(carpeta) / n).is_file()
               and (rehacer or foto_cambio(n, carpeta) or not foto_publicada(f"anuncios/{n.rsplit('.', 1)[0]}.webp"))}
    if not nombres:
        return {}
    por_ruta = ocr_cajas([str(Path(carpeta) / n) for n in sorted(nombres)])
    return {Path(r).name: c for r, c in por_ruta.items()}


def enlaces_validos(lista, carpeta=MINIATURAS, ocr=None, rehacer=False, persona=False):
    """Anuncios de referencia (máx. 4): enlace solo si es un post público de Facebook o un video de TikTok
    (nunca grupos de WhatsApp) y la foto del anuncio si el buscador la guardó."""
    salida = []
    for e in (lista or [])[:4]:
        e = e or {}
        url = str(e.get("url") or "")
        url = url if ENLACE_OK.match(url) or ENLACE_MARKETPLACE.match(url) else ""
        nombre = str(e.get("img") or "")
        img = subir_foto(nombre, carpeta, (ocr or {}).get(nombre), rehacer)
        if not url and not img and not str(e.get("texto") or "").strip():
            continue  # 25-11-2026: un comentario en post ajeno llega sin enlace ni foto, solo con su texto
        red = "tiktok" if "tiktok.com" in url else "facebook" if url else (e.get("red") if e.get("red") in Perfil.REDES else "")
        fecha = str(e.get("fecha") or "")[:16].replace("T", " ")  # «2026-11-18 15:42» (o solo el día)
        try:
            (datetime.strptime(fecha, "%Y-%m-%d %H:%M") if len(fecha) == 16 else date.fromisoformat(fecha))
        except ValueError:
            fecha = ""
        # Percy 01-12-2026 («para todos»): también las personas (maquinistas, ayudantes…) llevan el enlace a su post;
        # el texto en la ficha sigue con celulares tapados (antes, council 19-11, a las personas se les quitaba).
        salida.append({"url": url, "red": red, "fecha": fecha, "img": img, "texto": texto_anuncio(e.get("texto"), persona=persona)})
    return salida


def plano(texto):
    t = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def buscador(modelo):
    """Arma un diccionario palabra → objeto con nombre, slug y sinónimos (solo opciones activas)."""
    indice = {}
    for o in modelo.objects.filter(activo=True):
        for palabra in [o.nombre, o.slug.replace("-", " ")] + (o.sinonimos.split(",") if o.sinonimos else []):
            p = plano(palabra).strip()
            if p:
                indice[p] = o
    return indice


def encontrar(indice, texto):
    t = plano(texto).strip()
    if not t:
        return None
    if t in indice:
        return indice[t]
    for parte in t.replace("/", " ").replace("(", " ").split():
        for clave, obj in indice.items():
            if len(parte) > 3 and (clave.startswith(parte[:5]) or parte.startswith(clave[:5])):
                return obj
    return None


TANDA = 100  # fichas por transacción: si se corta internet, lo ya guardado se queda y la siguiente corrida sigue


def _destino_bd():
    """Qué base de datos es (PC, web o dev): cada una tiene su propia lista de fichas ya al día."""
    from django.db import connection
    s = connection.settings_dict
    # 13-12-2026: la misma base de Supabase entra por el pooler (postgres.<ref>@…pooler…) o directo (db.<ref>.supabase.co).
    # Con la dirección en la clave, cambiar de una a otra borraba la lista y se volvía a subir TODO.
    directo = re.match(r"db\.(\w+)\.supabase\.co$", s.get("HOST") or "")
    pooler = re.match(r"postgres\.(\w+)$", s.get("USER") or "") if "pooler.supabase" in (s.get("HOST") or "") else None
    if directo or pooler:
        esquema = re.search(r"search_path=(\w+)", str((s.get("OPTIONS") or {}).get("options", "")))
        clave = f"supabase|{(directo or pooler).group(1)}|{esquema.group(1) if esquema else 'public'}"
        return hashlib.sha1(clave.encode()).hexdigest()[:12]
    clave = f"{s['ENGINE']}|{s.get('HOST')}|{s.get('PORT')}|{s.get('NAME')}|{(s.get('OPTIONS') or {}).get('options', '')}"
    return hashlib.sha1(clave.encode()).hexdigest()[:12]


def _huella_fila(f):
    return hashlib.sha1(json.dumps(f, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]


# si cambia este archivo (otra regla de limpieza, de títulos…), se vuelven a revisar todas
VERSION = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:12]


class AlDia:
    """datos/importar_al_dia_<bd>.json: {huella privada de la ficha: huella de su fila}. Solo huellas, sin celulares."""

    def __init__(self, activo):
        self.activo = activo
        self.ruta = Path(settings.BASE_DIR) / "datos" / f"importar_al_dia_{_destino_bd()}.json"
        self.filas = {}
        if activo and self.ruta.is_file():
            try:
                d = json.loads(self.ruta.read_text(encoding="utf-8"))
                self.filas = d.get("filas", {}) if d.get("version") == VERSION else {}
            except ValueError:
                self.filas = {}

    def igual(self, ref, f):
        return self.activo and self.filas.get(ref) == _huella_fila(f)

    def anotar(self, ref, f):
        if self.activo:
            self.filas[ref] = _huella_fila(f)

    def olvidar(self, refs):
        for r in refs:
            self.filas.pop(r, None)

    def guardar(self):
        if not self.activo:
            return
        self.ruta.parent.mkdir(exist_ok=True)
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": VERSION, "filas": self.filas}), encoding="utf-8")
        os.replace(tmp, self.ruta)


def _slug_libre(perfil):
    """Igual que Perfil.save() (nombre → slug, -2, -3…), pero con UNA consulta: el modelo pregunta número por número y
    con 200 «taller-de-confeccion-en-san-juan-de-lurigancho» eran 200 consultas por ficha nueva (25-11-2026)."""
    from django.utils.text import slugify
    base = slugify(perfil.nombre)[:90] or perfil.tipo
    usados = set(Perfil.objects.filter(slug__startswith=base).exclude(pk=perfil.pk).values_list("slug", flat=True))
    slug, n = base, 2
    while slug in usados:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _poner(perfil, campo, objetos, nuevo):
    """m2m.set() solo si cambió (con prefetch, comparar no cuesta consultas; set() cuesta 2 o 3)."""
    objetos = set(objetos)
    if nuevo:
        if objetos:
            getattr(perfil, campo).set(objetos)
        return
    if {o.pk for o in getattr(perfil, campo).all()} != {o.pk for o in objetos}:
        getattr(perfil, campo).set(objetos)


# oficios que se piden sin nombrar máquina (07-12-2026)
OFICIOS_EN_TEXTO = [(re.compile(r"\b(habilitad\w*|ayudant\w*)\b", re.I), "ayudante-de-costura"),
                    (re.compile(r"\bmuestrist\w*\b", re.I), "muestrista")]

def fichas_del_buzon():
    """Fichas con un aviso que publicó el buzón del monitor (sitio/buzon_consumidor.py)."""
    from avisos.models import Aviso
    from sitio.models import RecepcionBuzon
    recibos = RecepcionBuzon.objects.filter(estado="confirmada", tipo_objeto="aviso", objeto_id__isnull=False)
    return Aviso.objects.filter(pk__in=recibos.values("objeto_id"), perfil__isnull=False).values("perfil_id")


class Command(BaseCommand):
    help = "Importa talleres y proveedores del buscador de Hipertex como fichas sin reclamar"

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(Path(settings.BASE_DIR) / "datos" / "hipertex.json"))
        parser.add_argument("--miniaturas", default=str(MINIATURAS), help="Carpeta de fotos del buscador de Hipertex")
        parser.add_argument("--rehacer-fotos", action="store_true", help="Vuelve a limpiar y subir todas las fotos")
        parser.add_argument("--solo-con-celular", action="store_true", help="Omitir fichas sin celular (no se podrán reclamar)")
        # Percy 25-11-2026: «no cargues algo tan antiguo, solo de los últimos 7 días siempre» (la tarea pasa --dias 7)
        parser.add_argument("--dias", type=int, default=0, help="Solo fichas con anuncio en los últimos N días (0 = todas)")
        # Percy 09-12-2026: «máquinas y personal, últimos 30 días»: tiendas de máquinas y talleres que buscan personal
        parser.add_argument("--dias-largos", type=int, default=0,
                            help="Tiendas y talleres que buscan personal: anuncio en los últimos N días (0 = igual que --dias)")
        parser.add_argument("--saltar-iguales", action="store_true",
                            help="No vuelve a guardar las fichas que no cambiaron desde la última corrida en esta BD")

    def handle(self, *args, **o):
        global _PUBLICADAS
        _PUBLICADAS = None  # la lista de fotos se pide de nuevo en cada corrida
        filas = json.loads(Path(o["archivo"]).read_text(encoding="utf-8"))
        avisar = bool(os.environ.get("CHAMBATEX_ACTUALIZACION_ID"))
        escala = os.environ.get("CHAMBATEX_PROGRESO_NUBE", "")  # «62:34»: esta BD es la de la web, se anota directo
        ultimo_aviso = [0.0]

        def progreso(porcentaje, etapa):
            if not avisar:
                return
            if not escala:
                self.stdout.write(f"PROGRESO|{porcentaje}|{etapa}")
                self.stdout.flush()
                return
            import time
            if time.monotonic() - ultimo_aviso[0] < 10:
                return
            ultimo_aviso[0] = time.monotonic()
            from django.db import DatabaseError
            from django.utils import timezone
            from sitio.models import Actualizacion
            base, ancho = (int(x) for x in escala.split(":"))
            pct = min(100, base + porcentaje * ancho // 100)
            try:
                Actualizacion.objects.filter(pk=int(os.environ["CHAMBATEX_ACTUALIZACION_ID"]), progreso__lte=pct,
                                             estado=Actualizacion.Estado.CORRIENDO).update(
                    progreso=pct, etapa=etapa[:120], progreso_actualizado=timezone.now())
            except (DatabaseError, ValueError):
                pass  # la barra no debe tumbar la carga

        progreso(8, "Leyendo anuncios del buscador")
        al_dia = AlDia(o["saltar_iguales"])
        limite = (date.today() - timedelta(days=o["dias"])).isoformat() if o["dias"] else ""
        largo = (date.today() - timedelta(days=o["dias_largos"])).isoformat() if o["dias"] and o["dias_largos"] else limite
        # 1) quiénes siguen en el buscador (todas, aunque sean antiguas: sirve para ocultar las que ya no salen)
        vistas, candidatas, omitidas, antiguas = set(), [], 0, 0
        for f in filas:
            cel = normalizar_celular(f.get("tel"))
            if o["solo_con_celular"] and len(cel) != 9:
                omitidas += 1
                continue
            clave = f"hipertex:{f['tipo']}:{f.get('clave') or cel}"
            ref = ref_privada(clave)
            vistas.add(ref)
            corte = largo if (f.get("tipo") == "tienda" or f.get("personal")) else limite
            if corte and str(f.get("ultimo") or "")[:10] < corte:
                antiguas += 1
                continue
            candidatas.append((f, cel, clave, ref))
        # 2) las que no cambiaron desde la última corrida (y siguen en la BD, visibles o como las dejó el equipo)
        sin_cambios = 0
        if al_dia.activo:
            iguales = sorted({ref for f, _, _, ref in candidatas if al_dia.igual(ref, f)})
            en_bd = set()
            for i in range(0, len(iguales), 500):
                en_bd |= set(Perfil.objects.filter(origen_ref__in=iguales[i:i + 500]).exclude(activo=False, oculto_por="sync")
                             .values_list("origen_ref", flat=True))
            pendientes = [c for c in candidatas if c[3] not in en_bd]
            sin_cambios = len(candidatas) - len(pendientes)
            candidatas = pendientes
        total = max(len(candidatas), 1)
        progreso(12, f"Revisando fotos de {len(candidatas)} fichas")
        ocr = ocr_pendientes([c[0] for c in candidatas], o["miniaturas"], o["rehacer_fotos"])
        self.stdout.write(f"Fotos para limpiar con OCR: {len(ocr)}")
        progreso(16, "Fotos revisadas")
        zonas, prendas, servicios, maquinas = buscador(Zona), buscador(Prenda), buscador(Servicio), buscador(TipoMaquina)
        rubros = buscador(Rubro)
        esp_slug = {e.slug: e for e in Especialidad.objects.filter(activo=True)}
        creadas = actualizadas = 0
        o["del_buzon"] = set(fichas_del_buzon().values_list("perfil_id", flat=True))
        for inicio in range(0, len(candidatas), TANDA):
            lote = candidatas[inicio:inicio + TANDA]
            previos = {}
            for p in (Perfil.objects.filter(origen_ref__in=[c[3] for c in lote]).order_by("pk")
                      .select_related("zona", "especialidad")
                      .prefetch_related("prendas", "servicios", "rubros", "busca_personal", "maquinas__tipo", "otros_oficios")):
                previos.setdefault(p.origen_ref, p)
            listas = []
            with transaction.atomic():
                for f, cel, clave, ref in lote:
                    nuevo, completa = self._una(f, cel, clave, ref, previos.get(ref), o, ocr, zonas, prendas, servicios,
                                                maquinas, rubros, esp_slug)
                    if nuevo is None:
                        omitidas += 1
                        continue
                    creadas += nuevo
                    actualizadas += not nuevo
                    if completa:
                        listas.append((ref, f))
            for ref, f in listas:  # recién confirmada la tanda en la BD
                al_dia.anotar(ref, f)
            al_dia.guardar()
            hechas = inicio + len(lote)
            progreso(20 + int(35 * hechas / total), f"Fichas: {hechas}/{len(candidatas)}")
        resumen = f"Creadas {creadas}, actualizadas {actualizadas}, sin cambios {sin_cambios}, "
        resumen += f"de más de {o['dias']} días {antiguas}, " if o["dias"] else ""
        resumen += f"omitidas {omitidas}"
        # ya no salen en el buscador (p. ej. eran clientes que piden taller): se ocultan, no se borran
        previas = Perfil.objects.filter(origen=Perfil.Origen.IMPORTADO, origen_ref__startswith="hipertex:").count()
        if len(vistas) < previas * 0.7:  # exportación vacía o a medias: no se oculta nada (mejor sobrar que borrar)
            self.stdout.write(self.style.WARNING(f"La exportación trae {len(vistas)} de {previas} fichas: no se oculta ninguna."))
            self.stdout.write(self.style.SUCCESS(resumen))
            return
        a_ocultar = (Perfil.objects.filter(origen=Perfil.Origen.IMPORTADO, origen_ref__startswith="hipertex:", dueno__isnull=True,
                                           activo=True).exclude(origen_ref__in=vistas)
                     .exclude(pk__in=fichas_del_buzon()))  # no vienen en la exportación: las trae el monitor
        refs = list(a_ocultar.values_list("origen_ref", flat=True))
        ocultas = a_ocultar.update(activo=False, oculto_por="sync")
        al_dia.olvidar(refs)  # si reaparecen, se vuelven a revisar
        al_dia.guardar()
        self.stdout.write(self.style.SUCCESS(f"{resumen}, ocultas por no estar en el buscador {ocultas}"))

    def _una(self, f, cel, clave, ref, perfil, o, ocr, zonas, prendas, servicios, maquinas, rubros, esp_slug):
        """Crea o actualiza UNA ficha. Devuelve (nuevo, completa) o (None, False) si se omite (tiene dueño).
        completa = False si alguna foto no se pudo publicar: no se anota como «al día» y se reintenta."""
        if perfil is None and len(clave) > 80:  # huellas viejas se sacaban de la clave cortada a 80 letras
            perfil = Perfil.objects.filter(origen_ref=ref_privada(clave[:80]), origen=Perfil.Origen.IMPORTADO).first()
            if perfil:
                perfil.origen_ref = ref
        if perfil and perfil.reclamado:
            return None, False  # ya es de alguien: no se toca lo que el dueño editó
        nuevo = perfil is None
        # Claude 03-12-2026: respondió QUITAR a la invitación: su número no vuelve a entrar. 21-12-2026: tampoco por una ficha
        # que ya existía sin número y ahora lo trae (se rescató del texto o de la foto): esa ficha también se oculta.
        if len(cel) == 9 and (nuevo or perfil.celular_huella != hash_celular(cel)):
            from directorio.gancho import OCULTO_QUITAR, pidio_quitar
            if pidio_quitar(hash_celular(cel)):
                if not nuevo:
                    Perfil.objects.filter(pk=perfil.pk).update(activo=False, oculto_por=OCULTO_QUITAR)
                return None, False
        perfil = perfil or Perfil(origen=Perfil.Origen.IMPORTADO, origen_ref=ref, tipo=f["tipo"])
        perfil.zona = encontrar(zonas, f.get("zona"))
        perfil.nombre = perfil.nombre or {"taller": "Taller importado", "tienda": "Tienda importada", "maquinista": "Maquinista importado"}.get(f["tipo"], "Proveedor importado")
        # 28-12-2026: lo que completó el buzón del monitor no se borra porque esta exportación venga sin teléfono o sin prendas
        del_buzon = not nuevo and perfil.pk in o["del_buzon"]
        if len(cel) == 9 or not del_buzon:
            perfil.celular_huella = hash_celular(cel) if len(cel) == 9 else ""
        if nuevo:  # dirección provisional única: el modelo no tiene que buscar «taller-importado-N» libre
            perfil.slug = "nueva-" + ref.rsplit(":", 1)[-1][:30]
        perfil.anuncios = min(int(f.get("anuncios") or 0), 32000)
        try:
            perfil.ultimo_anuncio = date.fromisoformat(f.get("ultimo") or "")
        except ValueError:
            perfil.ultimo_anuncio = None
        perfil.redes = ",".join(r for r in f.get("redes", []) if r in Perfil.REDES)[:40]
        perfil.enlaces = enlaces_validos(f.get("enlaces"), o["miniaturas"], ocr, o["rehacer_fotos"],
                                         persona=f["tipo"] == "maquinista")
        # al día = cada foto quedó publicada o se descartó a propósito (limpiar() no la publica); si falló, se reintenta
        nombres = [str((e or {}).get("img") or "") for e in (f.get("enlaces") or [])[:4]]
        completa = all(_REHECHAS.get(d) == "" or foto_publicada(d) for d in
                       (f"anuncios/{n.rsplit('.', 1)[0]}.webp" for n in nombres
                        if FOTO_OK.match(n) and (Path(o["miniaturas"]) / n).is_file()))
        # el celular que la persona puso en su anuncio público (Percy 18-11-2026); nunca va en el HTML
        wa = cel if len(cel) == 9 and cel.startswith("9") else ""
        perfil.whatsapp_anuncio = wa or (perfil.whatsapp_anuncio if del_buzon else "")
        # Percy 19-11-2026: maquinista de Facebook sin número → nombre y perfil para escribirle por DM
        fb = f.get("facebook") or {}
        ok = (f["tipo"] == "maquinista" and PERFIL_FB.match(str(fb.get("perfil") or ""))
              and not SEUDONIMO_FB.match(" ".join(str(fb.get("nombre") or "").split())))
        perfil.facebook_perfil = str(fb["perfil"])[:200] if ok else ""
        perfil.facebook_nombre = " ".join(str(fb.get("nombre") or "").split())[:80] if ok else ""
        if nuevo:
            perfil.save()  # necesita id para prendas, servicios, máquinas…
        prendas_f = {p for p in (encontrar(prendas, x) for x in f.get("prendas", [])) if p}
        if del_buzon:
            prendas_f |= set(perfil.prendas.all())
        _poner(perfil, "prendas", prendas_f, nuevo)
        servs = {s for s in (encontrar(servicios, x) for x in f.get("servicios", [])) if s}
        # Percy 19-11-2026: rubro solo si el nombre coincide EXACTO («Pretina y elástico» no es una tienda de avíos
        # por decir «elástico»); los vendedores de máquinas llegan como tipo «tienda» con su rubro.
        vende = {r for r in (rubros.get(plano(x).strip()) for x in f.get("servicios", [])) if r}
        vende |= {r for r in (encontrar(rubros, x) for x in f.get("rubros", [])) if r}
        if perfil.tipo == "proveedor" and vende and not servs:  # solo vende máquinas, telas o insumos: es una tienda
            perfil.tipo = "tienda"
        elif perfil.tipo == "tienda" and f["tipo"] == "proveedor" and servs:  # mal pasada a tienda antes (19-11-2026)
            perfil.tipo = "proveedor"
        _poner(perfil, "servicios", servs, nuevo)
        rubros_f = vende if perfil.tipo == "tienda" else set()
        _poner(perfil, "rubros", rubros_f, nuevo)
        maqs = {m for m in (encontrar(maquinas, x) for x in f.get("maquinas", [])) if m}
        actuales = {} if nuevo else {mp.tipo_id: mp for mp in perfil.maquinas.all()}
        faltan = [m for m in maqs if m.pk not in actuales]
        sobran = [mp.pk for tipo_id, mp in actuales.items() if tipo_id not in {m.pk for m in maqs}]
        for m in faltan:
            MaquinaPerfil.objects.get_or_create(perfil=perfil, tipo=m)
        if sobran:  # las que ya no salen en sus anuncios
            MaquinaPerfil.objects.filter(pk__in=sobran).delete()
        if faltan or sobran:
            getattr(perfil, "_prefetched_objects_cache", {}).pop("maquinas", None)
        esp = {MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in maqs} - {None}
        if perfil.tipo == "maquinista":  # su especialidad = la primera máquina que nombra (19-11-2026)
            orden = [MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in (encontrar(maquinas, x) for x in f.get("maquinas", [])) if m]
            orden += list(f.get("oficios") or [])  # ayudante / habilitador sin máquina (01-12-2026)
            orden = list(dict.fromkeys(e for e in orden if e and e in esp_slug))
            principal = esp_slug[orden[0]] if orden else None
            perfil.especialidad = principal
            _poner(perfil, "otros_oficios", [esp_slug[s] for s in orden[1:] if s in esp_slug and esp_slug[s] != principal], nuevo)
        if f.get("busca_personal"):  # Percy 07-12-2026: «¿nadie busca ayudante o habilitador?» no usan máquina: salen del texto
            texto_anuncios = " ".join(str((e or {}).get("texto") or "")
                                      for e in (f.get("enlaces") or []) + (f.get("personal") or []))
            esp |= {slug for rx, slug in OFICIOS_EN_TEXTO if rx.search(texto_anuncios)}
        _poner(perfil, "busca_personal", [esp_slug[s] for s in esp if s in esp_slug] if f.get("busca_personal") else [], nuevo)
        # sin zona, prendas ni servicios la ficha no ayuda a nadie: queda oculta hasta que la reclamen
        con_datos = bool(perfil.zona_id or prendas_f or servs or rubros_f or perfil.especialidad_id)
        if not con_datos:
            perfil.activo, perfil.oculto_por = False, "sin_datos"
        elif nuevo or perfil.activo or perfil.oculto_por in ("sync", "sin_datos"):
            perfil.activo, perfil.oculto_por = True, ""
        # si no, la ocultó el equipo desde el admin: se respeta
        # el título se rehace siempre (zona y prendas pueden cambiar); el slug sale de él solo al crear
        perfil.nombre = perfil.titulo_publico
        if nuevo:
            perfil.slug = _slug_libre(perfil)
        perfil.save()
        return nuevo, completa
