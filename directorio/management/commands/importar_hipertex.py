"""Importa fichas «sin reclamar» desde datos/hipertex.json (ver scripts/exportar_hipertex.py).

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
import re
from datetime import date, datetime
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


ENLACE_OK = re.compile(r"^https://(www\.)?(facebook\.com/groups/[\w.\-]+/posts/\d+/?|tiktok\.com/@[\w.\-]+/video/\d+)$")


def ref_privada(clave):
    """Huella HMAC de la clave de origen: sirve para no duplicar al reimportar sin guardar el celular ni el usuario."""
    return "hipertex:" + hmac.new(settings.HUELLA_KEY.encode(), clave.encode(), hashlib.sha256).hexdigest()[:40]


MINIATURAS = Path(r"D:\proyectos\hipertex\hipertex-avisos\datos\miniaturas")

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
    if default_storage.exists(destino) and not rehacer:
        return destino
    origen = Path(carpeta) / nombre
    if not origen.is_file() or cajas is None:
        return ""
    try:
        im = limpiar(origen, cajas)
    except (OSError, ValueError):
        return ""
    if default_storage.exists(destino):
        default_storage.delete(destino)
    if im is None:
        _REHECHAS[destino] = ""
        return ""
    im.thumbnail((640, 640))
    buf = BytesIO()
    im.save(buf, "WEBP", quality=72, method=4)
    try:
        _REHECHAS[destino] = default_storage.save(destino, ContentFile(buf.getvalue()))
    except OSError as e:  # 19-11-2026: un 400 de Supabase con UNA foto tumbaba toda la importación
        detalle = e.read()[:200].decode("utf-8", "replace") if hasattr(e, "read") else str(e)
        print(f"  foto {destino} no se subió: {detalle}")
        _REHECHAS[destino] = destino if default_storage.exists(destino) else ""
    return _REHECHAS[destino]


def ocr_pendientes(filas, carpeta=MINIATURAS, rehacer=False):
    """OCR de una sola pasada para todas las fotos que hay que publicar: {nombre: cajas}."""
    from django.core.files.storage import default_storage

    from directorio.fotos_anuncio import ocr_cajas

    nombres = {str((e or {}).get("img") or "") for f in filas for e in (f.get("enlaces") or [])[:4]}
    nombres = {n for n in nombres if FOTO_OK.match(n) and (Path(carpeta) / n).is_file()
               and (rehacer or not default_storage.exists(f"anuncios/{n.rsplit('.', 1)[0]}.webp"))}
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
        url = url if ENLACE_OK.match(url) else ""
        nombre = str(e.get("img") or "")
        img = subir_foto(nombre, carpeta, (ocr or {}).get(nombre), rehacer)
        if not url and not img:
            continue
        red = "tiktok" if "tiktok.com" in url else "facebook" if url else (e.get("red") if e.get("red") in Perfil.REDES else "")
        fecha = str(e.get("fecha") or "")[:16].replace("T", " ")  # «2026-11-18 15:42» (o solo el día)
        try:
            (datetime.strptime(fecha, "%Y-%m-%d %H:%M") if len(fecha) == 16 else date.fromisoformat(fecha))
        except ValueError:
            fecha = ""
        if persona:  # maquinista = persona natural: su post muestra nombre y celular; se queda solo el texto (council 19-11)
            url, red = "", ""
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


class Command(BaseCommand):
    help = "Importa talleres y proveedores del buscador de Hipertex como fichas sin reclamar"

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(Path(settings.BASE_DIR) / "datos" / "hipertex.json"))
        parser.add_argument("--miniaturas", default=str(MINIATURAS), help="Carpeta de fotos del buscador de Hipertex")
        parser.add_argument("--rehacer-fotos", action="store_true", help="Vuelve a limpiar y subir todas las fotos")
        parser.add_argument("--solo-con-celular", action="store_true", help="Omitir fichas sin celular (no se podrán reclamar)")

    @transaction.atomic
    def handle(self, *args, **o):
        filas = json.loads(Path(o["archivo"]).read_text(encoding="utf-8"))
        ocr = ocr_pendientes(filas, o["miniaturas"], o["rehacer_fotos"])
        self.stdout.write(f"Fotos para limpiar con OCR: {len(ocr)}")
        zonas, prendas, servicios, maquinas = buscador(Zona), buscador(Prenda), buscador(Servicio), buscador(TipoMaquina)
        rubros = buscador(Rubro)
        especialidades = Especialidad.objects.filter(activo=True)
        creadas = actualizadas = omitidas = 0
        vistas = set()
        for f in filas:
            cel = normalizar_celular(f.get("tel"))
            if o["solo_con_celular"] and len(cel) != 9:
                omitidas += 1
                continue
            clave = f"hipertex:{f['tipo']}:{f.get('clave') or cel}"
            ref = ref_privada(clave)
            vistas.add(ref)
            perfil = Perfil.objects.filter(origen_ref=ref).first()
            if perfil is None and len(clave) > 80:  # huellas viejas se sacaban de la clave cortada a 80 letras
                perfil = Perfil.objects.filter(origen_ref=ref_privada(clave[:80]), origen=Perfil.Origen.IMPORTADO).first()
                if perfil:
                    perfil.origen_ref = ref
            if perfil and perfil.reclamado:
                omitidas += 1  # ya es de alguien: no se toca lo que el dueño editó
                continue
            nuevo = perfil is None
            perfil = perfil or Perfil(origen=Perfil.Origen.IMPORTADO, origen_ref=ref, tipo=f["tipo"])
            perfil.zona = encontrar(zonas, f.get("zona"))
            perfil.nombre = perfil.nombre or {"taller": "Taller importado", "tienda": "Tienda importada", "maquinista": "Maquinista importado"}.get(f["tipo"], "Proveedor importado")
            perfil.celular_huella = hash_celular(cel) if len(cel) == 9 else ""
            if nuevo:
                perfil.slug = ""
            perfil.anuncios = min(int(f.get("anuncios") or 0), 32000)
            try:
                perfil.ultimo_anuncio = date.fromisoformat(f.get("ultimo") or "")
            except ValueError:
                perfil.ultimo_anuncio = None
            perfil.redes = ",".join(r for r in f.get("redes", []) if r in Perfil.REDES)[:40]
            perfil.enlaces = enlaces_validos(f.get("enlaces"), o["miniaturas"], ocr, o["rehacer_fotos"],
                                             persona=f["tipo"] == "maquinista")
            # el celular que la persona puso en su anuncio público (Percy 18-11-2026); nunca va en el HTML
            perfil.whatsapp_anuncio = cel if len(cel) == 9 and cel.startswith("9") else ""
            # Percy 19-11-2026: maquinista de Facebook sin número → nombre y perfil para escribirle por DM
            fb = f.get("facebook") or {}
            ok = f["tipo"] == "maquinista" and PERFIL_FB.match(str(fb.get("perfil") or ""))
            perfil.facebook_perfil = str(fb["perfil"])[:200] if ok else ""
            perfil.facebook_nombre = " ".join(str(fb.get("nombre") or "").split())[:80] if ok else ""
            perfil.save()
            perfil.prendas.set({p for p in (encontrar(prendas, x) for x in f.get("prendas", [])) if p})
            servs = {s for s in (encontrar(servicios, x) for x in f.get("servicios", [])) if s}
            # Percy 19-11-2026: rubro solo si el nombre coincide EXACTO («Pretina y elástico» no es una tienda de avíos
            # por decir «elástico»); los vendedores de máquinas llegan como tipo «tienda» con su rubro.
            vende = {r for r in (rubros.get(plano(x).strip()) for x in f.get("servicios", [])) if r}
            vende |= {r for r in (encontrar(rubros, x) for x in f.get("rubros", [])) if r}
            if perfil.tipo == "proveedor" and vende and not servs:  # solo vende máquinas, telas o insumos: es una tienda
                perfil.tipo = "tienda"
                perfil.save(update_fields=["tipo"])
            elif perfil.tipo == "tienda" and f["tipo"] == "proveedor" and servs:  # mal pasada a tienda antes (19-11-2026)
                perfil.tipo = "proveedor"
                perfil.save(update_fields=["tipo"])
            perfil.servicios.set(servs)
            perfil.rubros.set(vende if perfil.tipo == "tienda" else [])
            maqs = {m for m in (encontrar(maquinas, x) for x in f.get("maquinas", [])) if m}
            for m in maqs:
                MaquinaPerfil.objects.get_or_create(perfil=perfil, tipo=m)
            perfil.maquinas.exclude(tipo__in=maqs).delete()  # las que ya no salen en sus anuncios
            esp = {MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in maqs} - {None}
            if perfil.tipo == "maquinista":  # su especialidad = la primera máquina que nombra (19-11-2026)
                orden = [MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in (encontrar(maquinas, x) for x in f.get("maquinas", [])) if m]
                perfil.especialidad = especialidades.filter(slug__in=[e for e in orden if e][:1]).first()
                perfil.save(update_fields=["especialidad"])
            perfil.busca_personal.set(especialidades.filter(slug__in=esp) if f.get("busca_personal") else [])
            # sin zona, prendas ni servicios la ficha no ayuda a nadie: queda oculta hasta que la reclamen
            con_datos = bool(perfil.zona_id or perfil.prendas.exists() or perfil.servicios.exists()
                             or perfil.rubros.exists() or perfil.especialidad_id)
            if not con_datos:
                perfil.activo, perfil.oculto_por = False, "sin_datos"
            elif nuevo or perfil.activo or perfil.oculto_por in ("sync", "sin_datos"):
                perfil.activo, perfil.oculto_por = True, ""
            # si no, la ocultó el equipo desde el admin: se respeta
            # el título se rehace siempre (zona y prendas pueden cambiar); el slug sale de él solo al crear
            perfil.nombre = perfil.titulo_publico
            if nuevo:
                perfil.slug = ""
            perfil.save()
            creadas += nuevo
            actualizadas += not nuevo
        # ya no salen en el buscador (p. ej. eran clientes que piden taller): se ocultan, no se borran
        previas = Perfil.objects.filter(origen=Perfil.Origen.IMPORTADO, origen_ref__startswith="hipertex:").count()
        if len(vistas) < previas * 0.7:  # exportación vacía o a medias: no se oculta nada (mejor sobrar que borrar)
            self.stdout.write(self.style.WARNING(f"La exportación trae {len(vistas)} de {previas} fichas: no se oculta ninguna."))
            self.stdout.write(self.style.SUCCESS(f"Creadas {creadas}, actualizadas {actualizadas}, omitidas {omitidas}"))
            return
        ocultas = (Perfil.objects.filter(origen=Perfil.Origen.IMPORTADO, origen_ref__startswith="hipertex:", dueno__isnull=True,
                                         activo=True).exclude(origen_ref__in=vistas).update(activo=False, oculto_por="sync"))
        self.stdout.write(self.style.SUCCESS(f"Creadas {creadas}, actualizadas {actualizadas}, omitidas {omitidas}, "
                                             f"ocultas por no estar en el buscador {ocultas}"))
