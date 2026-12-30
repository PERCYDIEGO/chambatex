"""Adaptador de consumo configurado por destino, con acuses en la propia base receptora."""
import hashlib
import hmac
import importlib.util
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage, storages
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from PIL import Image

from avisos.models import REF_SIN_FICHA, Aviso, PedidoBloqueo, PedidoVisto
from avisos.repetidos import Indice, MARCA_OCR, VENTANA_REPETIDOS, mismo_anuncio, normal
from cuentas.models import hash_celular, normalizar_celular
from directorio.carga_manual import cargar, CargaError
from directorio.management.commands.importar_hipertex import ENLACE_MARKETPLACE, ENLACE_OK, texto_anuncio, ref_privada
from directorio.models import Perfil, TipoMaquina, Zona
from sitio.models import RecepcionBuzon


class Descartar(ValueError):
    pass


def ruta_registro():
    return Path(os.environ.get("MONITOR_REGISTRO") or
                Path(settings.BASE_DIR).parent / "monitor-scraping" / "datos" / "registro_cuentas.json")


@lru_cache(maxsize=1)
def detalles_monitor():
    """El lector guarda el lead sin prendas ni cantidad: se sacan aquí con las mismas reglas del monitor. Si el archivo
    falta, el error deja el lead en «error» (se reintenta), nunca en «descartada»."""
    ruta = ruta_registro().parent.parent / "detalles.py"
    carpeta = str(ruta.parent)
    if carpeta not in sys.path:
        sys.path.insert(0, carpeta)
    spec = importlib.util.spec_from_file_location("detalles_monitor", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# Lo que la captura de Facebook pega delante del anuncio: «bKcPNsb.com / Luis / [Texto de la imagen] …» (dominio al
# azar y cuenta lectora) o «m.me Fotos de la publicación de X 23 h, hace 23 horas, ver publicación lunes, 21 de
# diciembre de 2026 a las 10:22 am · …». texto_anuncio() corta ahí mismo y el anuncio quedaba vacío.
_DOMINIO = r"(?:(?=\w*[A-Z0-9])[A-Za-z0-9]{4,14}\.com|m\.me)"
RE_CABECERA = re.compile(rf"^\s*(?:{_DOMINIO}\s|Fotos de la publicación|\d+ (?:min|h|d|días?|sem)\b|(?:\S+\s+){{1,5}}\d+ (?:min|h|d|días?),)"
                         r".{0,260}?ver publicación\s+\w+, (\d{1,2}) de (\w+) de (\d{4})"
                         r"(?: a las [\d:]+\s*[ap]\.?\s?m\.?)?\s*(?:\d+ (?:min|h|d|días?)\s*)?·?\s*", re.S)
RE_DOMINIO_INICIO = re.compile(rf"^\s*(?:[A-Za-z0-9]{{4,14}}\.com|m\.me)\s*\n[^\n]{{1,40}}(?:\n|$)|^\s*{_DOMINIO}\s+(?:\S+\s+)?(?=\[Texto de la imagen\])")
# «SVbIXk.com Diego Busco costurera»: en una sola línea, la cuenta lectora es una palabra suelta que no empieza el anuncio
RE_CUENTA_INICIO = re.compile(rf"^\s*{_DOMINIO}\s+(?:(?!(?:Busc|Neces|Neses|Requ|Solic|Se|Vend|Ofre|Hola|Buen|Urge|Taller|Remat)[a-z]*\b)"
                              r"[A-Z][a-z]+\s+(?=[A-ZÁÉÍÓÚ¡¿*\[]))?")
RE_DOMINIO = re.compile(rf"(?<=\s){_DOMINIO}(?=\s|$)")
RE_OCR_INICIO = re.compile(r"^\s*\[Texto de la imagen\]\s*")
RE_RUIDO_ANTES_OCR = re.compile(
    rf"^\s*(?:(?:(?=\S*\u034f)\S+|[^\W_]{{1,3}})\s+)*"
    rf"(?:(?:[\w-]+\.com|m\.me)(?:[^\S\r\n]*\r?\n[^\r\n]{{1,40}}|[^\S\r\n]+\S+)?\s+)?"
    rf"(?={re.escape(MARCA_OCR)})")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre")


def limpiar_captura(texto):
    """(texto del anuncio sin lo que pega la captura, fecha que dice Facebook o None)."""
    t = RE_RUIDO_ANTES_OCR.sub("", str(texto or ""), count=1)
    t = re.sub(r"[\u034f\u200b-\u200f]", "", t).replace("\u202f", " ").strip()
    fecha = None
    cabecera = RE_CABECERA.match(t)
    if cabecera:
        dia, mes, anio = cabecera.groups()
        if mes.lower() in MESES:
            try:
                fecha = timezone.make_aware(datetime(int(anio), MESES.index(mes.lower()) + 1, int(dia), 12))
            except ValueError:
                pass
        t = t[cabecera.end():]
    t = RE_RUIDO_ANTES_OCR.sub("", t, count=1)
    t = RE_CUENTA_INICIO.sub("", RE_DOMINIO_INICIO.sub("", t))
    medio = RE_DOMINIO.search(t)
    if medio:  # «ANUNCIO xyz.com Luis ANUNCIO» o «título / xyz.com / Diego / [Texto de la imagen] …»
        antes, despues = t[:medio.start()].strip(), t[medio.start():]
        ocr = despues.find(MARCA_OCR)
        t = f"{antes}\n{despues[ocr + len(MARCA_OCR):]}" if ocr >= 0 and len(antes) < 40 else antes
    return RE_OCR_INICIO.sub("", t).strip(), fecha


RE_PIDE = re.compile(r"\b(busc|necesit|nesec|nesesi|requier|solicit|alg[uú]n|alguien|qui[eé]n)", re.I)
RE_CONFECCION = re.compile(r"\b(taller|confecc|costur|servicio|coser|ensambl|hacer|haga)", re.I)
# lugares de Chile que detalles.py no conoce
RE_OTRO_PAIS = re.compile(r"\b(maip[uú]|rancagua)\b", re.I)


def completar(dato):
    """El lead tal como lo guarda el lector, con lo que le falta para publicarse bien. Devuelve una copia."""
    from avisos.management.commands.importar_avisos_personal import RE_PIDE_SERVICIO, RE_POSTULANTE
    from directorio.maquinas import clasificar
    d, reglas = dict(dato), detalles_monitor()
    crudo = str(dato.get("texto") or "")
    d["texto"], fecha = limpiar_captura(crudo)
    d["texto_crudo"] = crudo
    if fecha and not d.get("fecha_publicacion") and fecha < timezone.now() - timedelta(days=1):
        d["fecha_publicacion"] = fecha.isoformat()
    if re.search(r"\bchambatex\b", crudo, re.I):
        raise Descartar("publicidad_propia")
    propio = texto_anuncio(d["texto"])  # sin los comentarios: «te hago polos» lo dice otra persona
    if not d.get("distrito") and not d.get("fuera_de_peru") and (
            reglas.es_extranjero(d["texto"]) or RE_OTRO_PAIS.search(d["texto"]) or clasificar(d["texto"])["extranjero"]):
        d["fuera_de_peru"] = "si"
    if d.get("tipo") == "cliente" and not d.get("prendas"):
        extra = reglas.extraer("cliente", propio, distrito=d.get("distrito") or "")
        d["prendas"] = extra["prendas"] or extra["servicios"]
        d["cantidad"] = d.get("cantidad") or extra["cantidad"]
        if not d["prendas"] and RE_PIDE.search(propio[:200]) and RE_CONFECCION.search(propio):
            d["prendas"] = "confección"
    elif d.get("tipo") == "taller":
        # el lector marca «taller» tanto al que ofrece como al que contrata; lo distingue su regla (keyword)
        from filtros import RE_NECESITA_MAL
        normal = RE_NECESITA_MAL.sub("necesit", reglas._n(d["texto"]))
        if (d.get("keyword") == "contrata_personal" or reglas.RE_CONTRATA_PERSONAL.search(normal)) \
                and not RE_PIDE_SERVICIO.search(d["texto"]) and not RE_POSTULANTE.search(d["texto"]):
            d["tipo"] = "personal"
    return d


def exportar_acuses(destino):
    """Proyección local de acuses de la BD remota, sin copiar datos personales."""
    if not os.environ.get("DATABASE_URL") or not destino.get("acuse_monitor"):
        return
    ruta = Path(destino["acuse_monitor"])
    if not ruta.is_absolute():
        ruta = ruta_registro().parent.parent / ruta
    filas = RecepcionBuzon.objects.filter(destino=destino["id"]).values(
        "origen_id", "estado", "detalle", "tipo_objeto", "objeto_id")
    dato = {"destino": destino["id"], "actualizado": timezone.now().isoformat(), "acuses": list(filas)}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(f".tmp.{os.getpid()}")
    temporal.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def configuracion():
    archivo = ruta_registro()
    registro = json.loads(archivo.read_text(encoding="utf-8-sig"))
    config = registro.get("config", {})
    destinos = config.get("entregas", {}).get("web", {}).get("consumidores", [])
    elegido = os.environ.get("MONITOR_CONSUMIDOR")
    candidatos = [d for d in destinos if d.get("id") == elegido] if elegido else [
        d for d in destinos if Path(d.get("raiz", "")).resolve() == Path(settings.BASE_DIR).resolve()]
    if len(candidatos) != 1:
        raise ImproperlyConfigured("Declara un consumidor web único para esta instalación en el registro del monitor")
    destino = candidatos[0]
    if not isinstance(destino.get("id"), str) or not destino.get("tipos"):
        raise ImproperlyConfigured("El consumidor debe declarar ID y reglas de tipos")
    if not destino.get("nichos") and not destino.get("todos_los_nichos"):
        raise ImproperlyConfigured("El consumidor debe declarar sus nichos o autorizar explícitamente todos")
    ruta = Path(os.environ.get("MONITOR_BUZON") or config.get("buzon", "datos/avisos_genericos.jsonl"))
    if not ruta.is_absolute():
        ruta = archivo.parent.parent / ruta
    return destino, ruta


def nicho_de(dato):
    """Percy 24-12-2026: 180 leads se perdían por no traer nicho. Las búsquedas de Marketplace son todas textiles, y los
    guardados antes de que existiera la etiqueta (sin la clave «nicho») también."""
    sin_etiqueta = dato.get("encontrado_en") == "marketplace" or dato.get("nicho") is None
    return dato.get("nicho") or ("textil" if sin_etiqueta else "")


def tipos_corregidos():
    """{id: tipo} que se corrigió en el monitor. Un archivo ilegible detiene la carga: no se publica con el tipo viejo."""
    archivo = ruta_registro().parent / "tipos_corregidos.json"
    return json.loads(archivo.read_text(encoding="utf-8-sig")) if archivo.is_file() else {}


def leer(ruta, nichos):
    salida, corregidos = {}, tipos_corregidos()
    with Path(ruta).open(encoding="utf-8-sig") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                dato = json.loads(linea)
            except ValueError:
                if not linea.endswith("\n"):
                    break  # última línea todavía en escritura; se recoge en la siguiente vuelta
                raise ValueError("Hay una línea inválida en el buzón; no se avanza silenciosamente") from None
            if isinstance(dato, dict) and dato.get("id") and (nichos is None or nicho_de(dato) in nichos):
                if tipo := corregidos.get(str(dato["id"])):
                    dato.update(tipo=tipo, tipo_corregido=True)
                salida.setdefault(str(dato["id"]), dato)
    return list(salida.values())


def momento(dato):
    try:
        valor = timezone.datetime.fromisoformat(str(dato.get("fecha_publicacion") or dato.get("capturado") or "").replace("Z", "+00:00"))
        return timezone.make_aware(valor) if timezone.is_naive(valor) else valor
    except ValueError:
        raise Descartar("fecha_no_valida") from None


def firma_ocr(texto):
    return normal((texto or "").partition(MARCA_OCR)[2])


def telefono(dato):
    cel = normalizar_celular(dato.get("contacto") or "")
    return cel if len(cel) == 9 and cel.startswith("9") else ""


PRENDAS_SIN_TITULO = {"ojal y botón", "deportiva", "bebé/niños", "gorras/accesorios"}  # rasgos del lector, no prendas


def titulo_ropa(dato, tipo):
    prendas = [p.strip().lower() for p in str(dato.get("prendas") or "").split(",")]
    prendas = [p.split("/")[0] for p in prendas if p and p not in PRENDAS_SIN_TITULO][:2]
    verbo = "Vende" if tipo == Aviso.Tipo.VENTA else "Busca comprar"
    return f"{verbo} {' y '.join(prendas) or 'ropa'} por mayor"


def importar_sin_ficha(dato, destino, regla, cuando, dias, url, zona):
    """Percy 22-12-2026: compra de máquinas y ropa por mayor van a Avisos sin ficha (no son talleres ni tiendas de
    insumos) y se contactan por su publicación; por eso sin enlace no sirven."""
    from avisos.management.commands.importar_avisos_personal import RE_REVISAR
    from directorio import maquinas as M
    tipo, categoria = regla["aviso"], regla.get("categoria", "")
    if categoria not in Aviso.Categoria.values:
        raise Descartar("regla_de_tipo_invalida")
    if not url:
        raise Descartar("sin_enlace")
    crudo = dato.get("texto") or ""
    publico = texto_anuncio(crudo)
    if not publico:
        raise Descartar("texto_publicable_insuficiente")
    c = M.clasificar(crudo)
    if c["extranjero"]:
        raise Descartar("fuera_de_zona")
    ref = REF_SIN_FICHA + hmac.new(settings.HUELLA_KEY.encode(), f"{destino['id']}:{dato['id']}".encode(),
                                   hashlib.sha256).hexdigest()[:50]
    previos = Aviso.objects.filter(tipo=tipo, categoria=categoria, origen=Aviso.Origen.IMPORTADO,
                                   origen_ref__startswith=REF_SIN_FICHA)
    # el mismo anuncio pegado en varios grupos es un solo aviso; si se ocultó, sigue oculto
    existente = previos.filter(Q(origen_ref=ref) | Q(enlace=url) | Q(detalle=publico[:1200]) & (
        Q(vence__gt=timezone.now()) | Q(estado=Aviso.Estado.OCULTO))).first()
    if not existente:  # ya salió con su ficha
        con_ficha = Aviso.objects.filter(enlace=url, origen=Aviso.Origen.IMPORTADO, perfil__activo=True,
                                         estado=Aviso.Estado.ACTIVO)
        if dato.get("tipo_corregido"):
            con_ficha = con_ficha.filter(tipo=tipo)
        existente = next((a for a in con_ficha if mismo_anuncio(a.detalle, publico)), None)
    if existente:
        return "aviso", existente.pk
    unico = None
    if categoria == Aviso.Categoria.ROPA:
        titulo = titulo_ropa(dato, tipo)
    else:
        tipos = [t for t in c["tipos"] if t != "repuestos-y-motores"]
        unico = TipoMaquina.objects.filter(slug=tipos[0]).first() if len(tipos) == 1 else None
        titulo = "Compra máquinas de coser"  # nombra varias o ninguna: no se elige una por él
        if unico:
            titulo = f"Busca comprar: {M.titulo_item(crudo, c, {unico.slug: unico.nombre})}"
    aviso = Aviso.objects.create(
        origen=Aviso.Origen.IMPORTADO, origen_ref=ref, tipo=tipo, titulo=titulo[:90], detalle=publico[:1200],
        zona=zona, enlace=url, categoria=categoria, tipo_maquina=unico,
        marca=c["marca"][:40] if unico else "", creado=cuando, vence=cuando + timedelta(days=dias),
        estado=Aviso.Estado.OCULTO if RE_REVISAR.search(crudo) else Aviso.Estado.ACTIVO)
    return "aviso", aviso.pk


def copias_sin_ficha():
    """Copias invisibles que dejaba importar_avisos_leads hasta el 23-12-2026. No cuentan como publicadas."""
    return Aviso.objects.filter(perfil__isnull=True, autor__isnull=True, origen=Aviso.Origen.IMPORTADO,
                                origen_ref__startswith="hxl:", estado=Aviso.Estado.ACTIVO)


def renovar(aviso, cuando, dias, url):
    """Lo volvieron a publicar: el mismo aviso con la fecha y el enlace nuevos (si no, el vencido se tragaría al nuevo)."""
    if aviso.estado == Aviso.Estado.ACTIVO and cuando > aviso.creado:
        aviso.creado, aviso.vence, aviso.enlace = cuando, cuando + timedelta(days=dias), url or aviso.enlace
        aviso.save(update_fields=["creado", "vence", "enlace"])
    return aviso.pk


# Percy 24-12-2026: «tapete» es costura solo si habla de prendas; si no, es una alfombra
RE_AJENO = re.compile(r"^\W*tapetes?\b(?!.*\b(?:polos?|prendas?|costur\w*|servicios?|tapeteras?|remall\w*)\b)"
                      r"|\bm[aá]quina de remo\b|\bcodos de 90", re.I | re.S)


def importar(dato, destino, contexto):
    dato = completar(dato)
    if dato.get("tipo") == "personal" and "personal" not in destino.get("tipos", {}):
        dato["tipo"] = "taller"  # el destino no recibe avisos de personal
    regla = destino.get("tipos", {}).get(dato.get("tipo"))
    if not regla:
        raise Descartar("tipo_sin_regla_en_destino")
    if destino.get("excluir_fuera_zona", True) and dato.get("fuera_de_peru"):
        raise Descartar("fuera_de_zona")
    cuando = momento(dato)
    dias = int(regla.get("dias", 14))
    if cuando < timezone.now() - timedelta(days=dias) or cuando > timezone.now() + timedelta(hours=1):
        raise Descartar("fuera_de_vigencia")
    url = str(dato.get("url") or "").split("?")[0]
    # el artículo de Marketplace es su único contacto; no vale en pedidos ni avisos de personal (importar_hipertex)
    marketplace = regla["clase"] != "pedido" and regla.get("ficha") != "personal" and ENLACE_MARKETPLACE.match(url)
    if marketplace and RE_AJENO.search(dato.get("texto") or ""):
        raise Descartar("ajeno_al_rubro")
    url = url if ENLACE_OK.match(url) or marketplace else ""
    zona = contexto["zonas"].get(str(dato.get("distrito") or "").casefold())
    cel = telefono(dato)
    if regla["clase"] == "pedido":
        prendas = [p.strip().lower() for p in str(dato.get("prendas") or "").split(",") if p.strip()][:4]
        if not prendas:
            raise Descartar("pedido_sin_prenda")
        texto_pedido = dato.get("texto_crudo") or dato.get("texto") or ""
        pide = bool(re.search(r"\b(?:busco\b|busca\b|buscamos\b|necesit\w*|nesec\w*|nesesi\w*|solicit\w*|requier\w*|urg[ea]\w*|cotiz\w*|alguien\b|alg[uú]n\b|qui[eé]n\b)", texto_pedido, re.I))
        contacto_explicito = bool(str(dato.get("contacto") or "").strip())
        # El contacto propio del registro vale aunque el mismo número aparezca en otro tipo de aviso;
        # solo se descarta si hay señales fuertes de ambigüedad (comentarios/varios números/spam).
        if (dato.get("encontrado_en") not in ("publicacion", "mensaje")
                or len(contexto["pedidos_tel"].get(cel, ())) > 3
                or len(set(re.findall(r"9\d{8}", re.sub(r"[ .-]", "", texto_pedido)))) > 1
                or (cel in contexto["otro_tipo"] and not pide and not contacto_explicito)):
            cel = ""
        cantidad = re.search(r"\d[\d.,]*", str(dato.get("cantidad") or ""))
        unidades = int(re.sub(r"\D", "", cantidad.group())) if cantidad else None
        if unidades and unidades >= 1_000_000:
            unidades = None
        bloqueado = bool(cel and PedidoBloqueo.huella_de(cel) in contexto["bloqueados"])
        datos = {"prendas": ", ".join(prendas)[:120], "cantidad": unidades, "zona": zona,
                 "publicado": cuando, "whatsapp": "" if bloqueado else cel, "enlace": url}
        if bloqueado:
            datos.update(oculto=True, enlace="", facebook="", foto="")
        obj, _ = PedidoVisto.objects.update_or_create(
            ref=ref_privada("pedido:" + (url or str(dato["id"]))), defaults=datos)
        return "pedido", obj.pk
    ficha, tipo = regla.get("ficha"), regla.get("aviso")
    if not ficha and tipo in (Aviso.Tipo.COMPRA, Aviso.Tipo.VENTA):
        return importar_sin_ficha(dato, destino, regla, cuando, dias, url, zona)
    if ficha not in ("taller", "proveedor", "maquinista", "tienda", "personal") or tipo not in dict(Aviso.Tipo.choices):
        raise Descartar("regla_de_tipo_invalida")
    if ficha == "maquinista":
        url = ""  # El enlace de una persona expone su nombre; misma regla que carga_manual.
    previo = None
    if cel:
        previo = Perfil.objects.filter(tipo="taller" if ficha == "personal" else ficha,
                                       celular_huella=hash_celular(cel)).first()
        # «sync» y «sin_datos» los pone la carga automática, no el equipo: un anuncio nuevo la vuelve a mostrar
        if previo and (previo.reclamado or not previo.activo and previo.oculto_por not in ("sync", "sin_datos")):
            raise Descartar("perfil_protegido_o_moderado")
    publico = texto_anuncio(dato.get("texto") or "", persona=ficha == "maquinista")
    if not publico:
        raise Descartar("texto_publicable_insuficiente")
    ref = hmac.new(settings.HUELLA_KEY.encode(), f"{destino['id']}:{dato['id']}".encode(), hashlib.sha256).hexdigest()
    huella = "hxl:" + hashlib.sha1(f"0|{publico[:120]}".encode()).hexdigest()[:40]
    copias_sin_ficha().filter(Q(origen_ref=huella) | (Q(enlace=url) if url else Q(pk__in=[]))).delete()
    previos = Aviso.objects.filter(origen_ref=ref)
    if ficha == "personal":  # el que salió mal como servicio está oculto: no es este aviso
        previos = previos.exclude(tipo=Aviso.Tipo.SERVICIO)
    if dato.get("tipo_corregido"):  # el que salió con el tipo equivocado tampoco
        previos = previos.filter(tipo=tipo)
    existente = previos.first()
    if not existente and url:
        mismos = Aviso.objects.filter(enlace=url, origen=Aviso.Origen.IMPORTADO)
        if ficha == "personal":
            mismos = mismos.exclude(tipo=Aviso.Tipo.SERVICIO)
        if dato.get("tipo_corregido"):
            mismos = mismos.filter(tipo=tipo)
        existente = min((a for a in mismos if abs(a.creado - cuando) <= VENTANA_REPETIDOS
                         and mismo_anuncio(a.detalle, publico)),
                        key=lambda a: a.estado != Aviso.Estado.ACTIVO, default=None)
    ocr = firma_ocr(dato.get("texto_crudo") or dato.get("texto"))
    if not existente and previo:
        candidatos = Aviso.objects.filter(perfil=previo, origen=Aviso.Origen.IMPORTADO)
        if ficha == "personal":
            candidatos = candidatos.exclude(tipo=Aviso.Tipo.SERVICIO)
        existente = Indice(candidatos, contexto.get("ocr_por_aviso")).buscar(
            ref=ref, enlace=url, texto=publico, perfil_id=previo.pk, tipo=tipo, cuando=cuando, ocr=ocr)
    if existente:
        if existente.estado == Aviso.Estado.ACTIVO:  # la carga apagó su ficha mientras el lead esperaba en la cola
            Perfil.objects.filter(pk=existente.perfil_id, activo=False, oculto_por="sync",
                                  dueno__isnull=True).update(activo=True, oculto_por="")
        return "aviso", existente.pk  # nunca desoculta ni modifica una moderación previa
    from avisos.management.commands.importar_avisos_personal import RE_REVISAR, limpiar_extra, titulo_aviso
    if ficha == "personal":  # carga_manual también reconoce esta huella
        if dato.get("tipo_corregido"):  # la copia equivocada y oculta tiene la misma huella: la suelta para la buena
            for pk in Aviso.objects.filter(origen_ref=huella, estado=Aviso.Estado.OCULTO, autor__isnull=True).exclude(
                    tipo=tipo).values_list("pk", flat=True):
                Aviso.objects.filter(pk=pk).update(origen_ref=f"mal:{pk}")
        existente = Aviso.objects.filter(origen_ref=huella).first()
        if existente:
            ocr_anterior = contexto.get("ocr_por_aviso", {}).get(existente.pk, ())
            if not previo or (existente.perfil_id == previo.pk and abs(existente.creado - cuando) <= VENTANA_REPETIDOS
                              and normal(existente.detalle) == normal(limpiar_extra(publico))
                              and (not ocr_anterior or ocr in ocr_anterior)):
                return "aviso", renovar(existente, cuando, dias, url)
    try:
        perfil, aviso, _ = cargar(tipo=ficha, texto=dato.get("texto") or "", zona=zona, whatsapp=cel, enlace=url)
    except CargaError as exc:
        if "ya está" not in str(exc):
            raise Descartar("validacion_o_perfil_protegido") from None
        perfil = Perfil.objects.filter(tipo="taller" if ficha == "personal" else ficha,
                                       celular_huella=hash_celular(cel), dueno=None).first() if cel else None
        if not perfil:
            raise Descartar("duplicado_sin_perfil_resoluble") from None
        aviso = None
    if aviso:
        aviso.creado, aviso.vence = cuando, cuando + timedelta(days=dias)
        if RE_REVISAR.search(dato["texto"]):
            aviso.estado = Aviso.Estado.OCULTO
        aviso.save(update_fields=["creado", "vence", "estado"])
        return "aviso", aviso.pk
    # la misma persona pegó el mismo texto en otro grupo
    existente = Indice(Aviso.objects.filter(perfil=perfil, origen=Aviso.Origen.IMPORTADO), contexto.get("ocr_por_aviso")).buscar(
        ref=ref, enlace=url, texto=publico, perfil_id=perfil.pk, tipo=tipo, cuando=cuando, ocr=ocr)
    if existente:
        return "aviso", existente.pk
    titulo, detalle = publico.splitlines()[0], publico
    if ficha == "personal":
        detalle = limpiar_extra(publico)
        titulo = titulo_aviso(perfil, detalle)
    aviso = Aviso.objects.create(perfil=perfil, origen=Aviso.Origen.IMPORTADO, origen_ref=ref, tipo=tipo,
                                 titulo=titulo[:90], detalle=detalle[:1200], zona=zona,
                                 enlace=url, categoria=regla.get("categoria", ""), creado=cuando,
                                 vence=cuando + timedelta(days=dias),
                                 estado=Aviso.Estado.OCULTO if RE_REVISAR.search(dato.get("texto") or "") else Aviso.Estado.ACTIVO)
    return "aviso", aviso.pk


def _limites_bd():
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout = '5s'")
            cursor.execute("SET statement_timeout = '30s'")


def sincronizar(destino, ruta, limite=50, nicho=None, dry_run=False):
    _limites_bd()
    nichos = None if destino.get("todos_los_nichos") else set(destino["nichos"])
    if nicho:
        if nichos is not None and nicho not in nichos:
            raise ImproperlyConfigured("El nicho no está autorizado para este consumidor")
        nichos = {nicho}
    filas = leer(ruta, nichos)
    acuses = {r.origen_id: r for r in RecepcionBuzon.objects.filter(destino=destino["id"])}
    pendientes = [d for d in filas if not acuses.get(d["id"]) or acuses[d["id"]].estado not in ("confirmada", "descartada")]
    pendientes.sort(key=lambda d: (acuses[d["id"]].intentos if d["id"] in acuses else 0, d.get("capturado", "")))
    lote = pendientes[:limite]
    resultado = {"destino": destino["id"], "procesadas": 0, "confirmadas": 0, "descartadas": 0,
                 "errores": 0, "pendientes_antes": len(pendientes), "simulacion": dry_run}
    if dry_run:
        resultado["ids"] = [d["id"] for d in lote]
        return resultado
    # Percy 24-12-2026: como con la Central, primero la foto y después el lead. Si falla, el lead entra igual y
    # completar_fotos la reintenta al final de la carga.
    fotos = {}
    try:
        fotos = fotos_del_lote(lote)
    except Exception as exc:
        resultado["fotos_error"] = type(exc).__name__
    _limites_bd()  # el OCR pudo cerrar la conexión
    contexto = {"zonas": {z.nombre.casefold(): z for z in Zona.objects.filter(activo=True)},
                "bloqueados": set(PedidoBloqueo.objects.values_list("huella", flat=True)),
                "otro_tipo": {telefono(d) for d in filas if d.get("tipo") != "cliente"},
                "pedidos_tel": defaultdict(set), "ocr_por_aviso": defaultdict(set)}
    for d in filas:
        if d.get("tipo") == "cliente":
            contexto["pedidos_tel"][telefono(d)].add(d.get("url") or d["id"])
        acuse = acuses.get(d["id"])
        if acuse and acuse.estado == "confirmada" and acuse.tipo_objeto == "aviso" and (ocr := firma_ocr(d.get("texto"))):
            contexto["ocr_por_aviso"][acuse.objeto_id].add(ocr)
    for dato in lote:
        try:
            with transaction.atomic():
                recibo, _ = RecepcionBuzon.objects.get_or_create(destino=destino["id"], origen_id=dato["id"])
                recibo = RecepcionBuzon.objects.select_for_update().get(pk=recibo.pk)
                if recibo.estado in ("confirmada", "descartada"):
                    continue
                with transaction.atomic():
                    tipo, pk = importar(dato, destino, contexto)
                recibo.estado, recibo.tipo_objeto, recibo.objeto_id = "confirmada", tipo, pk
                recibo.detalle = "con_foto" if poner_foto(tipo, pk, fotos.get(dato["id"])) else ""
                recibo.intentos += 1
                recibo.actualizado = timezone.now()
                recibo.save()
            if tipo == "aviso" and (ocr := firma_ocr(dato.get("texto"))):
                contexto["ocr_por_aviso"][pk].add(ocr)
            resultado["confirmadas"] += 1
        except Exception as exc:
            estado = "descartada" if isinstance(exc, Descartar) else "error"
            recibo, _ = RecepcionBuzon.objects.get_or_create(destino=destino["id"], origen_id=dato["id"])
            recibo.estado, recibo.detalle = estado, str(exc) if isinstance(exc, Descartar) else type(exc).__name__
            recibo.intentos += 1
            recibo.actualizado = timezone.now()
            recibo.save()
            resultado["descartadas" if estado == "descartada" else "errores"] += 1
        resultado["procesadas"] += 1
    resultado["pendientes_despues"] = RecepcionBuzon.objects.filter(destino=destino["id"], estado="error").count() + max(0, len(pendientes)-len(lote))
    return resultado


def archivo_foto(dato, carpeta):
    """Miniatura que guardó el buscador: sha1(enlace del post o «whatsapp:<id>»)[:16], como scripts/exportar_leads.py::_img."""
    whatsapp = dato.get("red") == "whatsapp"
    url = f"whatsapp:{dato['id']}" if whatsapp else str(dato.get("url") or "").split("?")[0].rstrip("/")
    if not url or dato.get("encontrado_en") == "comentario":  # quien comenta no es dueño de la foto del post
        return ""
    clave = hashlib.sha1(url.encode()).hexdigest()[:16]
    # en WhatsApp el .png es una captura de la pantalla del lector (chats, nombres), no la foto del mensaje
    tipos = (".jpg", ".jpeg", ".webp") if whatsapp else (".jpg", ".jpeg", ".png", ".webp")
    return next((clave + ext for ext in tipos if (carpeta / (clave + ext)).is_file()), "")


def foto_apta(nombre, bloqueadas):
    from directorio.fotos_anuncio import rechazada
    from directorio.management.commands import importar_hipertex as H
    webp = f"anuncios/{nombre.rsplit('.', 1)[0]}.webp"
    # con huella guardada y sin publicar: limpiar() ya la rechazó, no se repite el OCR en cada vuelta
    return webp not in bloqueadas and not rechazada(H.MINIATURAS / nombre) and (
        H.foto_publicada(webp) or H.foto_cambio(nombre) or nombre not in H._huellas())


def preparar_fotos(nombres):
    """Limpia, revisa y sube las miniaturas: {nombre: ruta publicada}. Va fuera de toda transacción: el OCR tarda."""
    from directorio.fotos_anuncio import con_datos_personales, limpiar, ocr_cajas, rechazar
    from directorio.management.commands import importar_hipertex as H
    if not nombres:
        return {}
    if connection.vendor == "postgresql" and not hasattr(default_storage, "listar"):
        raise ImproperlyConfigured("Faltan las claves del Storage: la foto quedaría solo en la PC")
    webps = {n: f"anuncios/{n.rsplit('.', 1)[0]}.webp" for n in nombres}
    listas = {n for n, w in webps.items() if H.foto_publicada(w) and not H.foto_cambio(n)}
    faltan = sorted(str(H.MINIATURAS / n) for n in webps if n not in listas)
    cajas = {Path(r).name: c for r, c in ocr_cajas(faltan, timeout=240).items()} if faltan else {}
    if len(faltan) > 1 and not cajas:  # sin esto la carga diría «fotos: 0», igual que cuando no hay nada que poner
        raise RuntimeError("El OCR no leyó ninguna foto: se reintenta en la próxima carga")
    limpias = {n: im for n, c in cajas.items() if (im := limpiar(H.MINIATURAS / n, c)) is not None}
    for n in listas:  # ya está en la web por otro importador: se revisa tal como se ve
        with default_storage.open(webps[n]) as f, Image.open(f) as im:
            limpias[n] = im.convert("RGB")
    delatan, sin_leer = con_datos_personales(limpias, timeout=240)
    if not connection.in_atomic_block:
        connection.close()  # tras minutos de OCR el pooler pudo cortarla: Django abre otra
    if limpias and len(sin_leer) == len(limpias):
        raise RuntimeError("El OCR no revisó las fotos: no se publica ninguna")
    for nombre in delatan:
        rechazar(H.MINIATURAS / nombre)
    fotos = {}
    for nombre in webps:
        if nombre not in limpias and nombre in cajas:
            H.subir_foto(nombre, cajas=cajas[nombre])  # sin aviso que mostrar: anota la huella y no se repite el OCR
        elif nombre in limpias and nombre not in delatan | sin_leer:
            fotos[nombre] = H.subir_foto(nombre, cajas=cajas.get(nombre))
    return fotos


def fotos_del_lote(lote):
    """{id del lead: foto publicada} de los leads que están por entrar."""
    from avisos.management.commands.importar_avisos_leads import fotos_bloqueadas
    from directorio.management.commands import importar_hipertex as H
    bloqueadas = fotos_bloqueadas()
    nombres = {d["id"]: n for d in lote if (n := archivo_foto(d, H.MINIATURAS)) and foto_apta(n, bloqueadas)}
    fotos = preparar_fotos(list(dict.fromkeys(nombres.values())))
    return {i: fotos.get(n) for i, n in nombres.items()}


def poner_foto(tipo, pk, foto):
    """Guarda la foto en el aviso (y en el anuncio de su ficha) o en el pedido, solo si sigue sin foto y sin dueño."""
    from avisos.management.commands.importar_avisos_personal import limpiar_extra
    if not foto:
        return False
    if tipo == "pedido":
        return bool(PedidoVisto.objects.filter(pk=pk, foto="", oculto=False).update(foto=foto))
    if tipo != "aviso":
        return False
    with transaction.atomic():
        a = Aviso.objects.filter(pk=pk).first()
        # durante el OCR alguien pudo reclamar la ficha o el equipo ocultar el aviso: se vuelve a mirar
        perfil = Perfil.objects.select_for_update().filter(pk=a.perfil_id).first() if a else None
        if not a or perfil and perfil.dueno_id:
            return False
        if not Aviso.objects.filter(pk=pk, foto="", imagen="", estado=Aviso.Estado.ACTIVO,
                                    autor__isnull=True).update(foto=foto):
            return False
        for e in (perfil.enlaces or []) if perfil else []:
            texto = str(e.get("texto") or "")
            if not e.get("img") and (e.get("url") == a.enlace if a.enlace else
                                     texto and a.detalle in (texto[:1200], limpiar_extra(texto)[:1200])):
                e["img"] = foto
                Perfil.objects.filter(pk=perfil.pk).update(enlaces=perfil.enlaces)
                break
        return True


def ocultar_pedidos_repetidos():
    """Percy 29-12-2026: el mismo cliente en dos grupos salía dos veces; esta carga nunca llamaba a la regla."""
    from directorio.management.commands import importar_hipertex as H
    huellas = {}
    for foto in PedidoVisto.recientes().exclude(foto="").values_list("foto", flat=True):
        # del archivo mismo: a fotos_huellas_<bd>.json le faltan fotos ya publicadas (469 y 471)
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            ruta = H.MINIATURAS / (Path(foto).stem + ext)
            if ruta.is_file():
                huellas[foto] = hashlib.md5(ruta.read_bytes()).hexdigest()
                break
    return PedidoVisto.ocultar_repetidos(huellas=huellas)


def completar_fotos(destino, ruta, maximo=20, dry_run=False):
    """Percy 24-12-2026 («está el lead pero no su imagen»): el buzón publicaba el aviso sin foto. Pone la foto ya limpia
    en los avisos activos del buzón que no la tienen y en el anuncio de su ficha (importar_avisos_leads copia de ahí y
    la volvería a vaciar), y en los pedidos de clientes. La que aún muestra un celular, un correo o un currículum no se
    publica. Corre en cada carga y reintenta la que no se pudo subir; si el equipo quita una foto ya puesta, no vuelve
    (el recibo queda «con_foto»)."""
    from avisos.management.commands.importar_avisos_leads import fotos_bloqueadas
    from directorio.management.commands import importar_hipertex as H
    nombres = {}
    for d in leer(ruta, None if destino.get("todos_los_nichos") else set(destino["nichos"])):
        nombre = archivo_foto(d, H.MINIATURAS)
        if nombre:
            nombres[str(d["id"])] = nombre
    recibos = {(t, pk): origen for t, pk, origen in RecepcionBuzon.objects.filter(
        destino=destino["id"], estado="confirmada", tipo_objeto__in=("aviso", "pedido"))
        .order_by("actualizado").values_list("tipo_objeto", "objeto_id", "origen_id")}
    objetos = [(a, recibos[("aviso", a.pk)]) for a in Aviso.objects.filter(
        foto="", imagen="", estado=Aviso.Estado.ACTIVO, autor__isnull=True, origen=Aviso.Origen.IMPORTADO,
        vence__gt=timezone.now()).select_related("perfil").order_by("-creado")
        if ("aviso", a.pk) in recibos and not (a.perfil and a.perfil.dueno_id)]
    objetos += [(p, recibos[("pedido", p.pk)]) for p in PedidoVisto.recientes().filter(foto="")
                if ("pedido", p.pk) in recibos]
    bloqueadas = fotos_bloqueadas()
    ya_puestas = set(RecepcionBuzon.objects.filter(destino=destino["id"], detalle="con_foto").values_list("tipo_objeto", "objeto_id"))
    pares = []
    for a, origen in objetos:
        nombre = nombres.get(origen)
        clave = ("pedido" if isinstance(a, PedidoVisto) else "aviso", a.pk)
        if not nombre or clave in ya_puestas:
            continue
        if foto_apta(nombre, bloqueadas):
            pares.append((a, clave, nombre))
    pares = pares[:maximo]
    if dry_run:
        return [(type(a).__name__, a.pk, nombre) for a, _, nombre in pares]
    fotos = preparar_fotos([n for _, _, n in pares])
    puestas = 0
    for _, (tipo, pk), nombre in pares:
        if poner_foto(tipo, pk, fotos.get(nombre)):
            RecepcionBuzon.objects.filter(destino=destino["id"], tipo_objeto=tipo, objeto_id=pk).update(detalle="con_foto")
            puestas += 1
    return puestas


# Descartes normales: no dicen que algo se rompió
MOTIVOS_NORMALES = ("fuera_de_zona", "ajeno_al_rubro", "fuera_de_vigencia", "publicidad_propia", "duplicado_sin_perfil_resoluble")


def revisar_salud(destino, ruta, horas=24, minimo=5):
    """Percy 23-12-2026 («que no vuelva a pasar»): del 19 al 22-12 se descartó el 100 % de los clientes y nadie se
    enteró. Devuelve los problemas de las últimas `horas`, por tipo de lead; lista vacía = todo bien."""
    desde = timezone.now() - timedelta(hours=horas)
    filas = leer(ruta, None if destino.get("todos_los_nichos") else set(destino["nichos"]))
    tipos = {str(d["id"]): d.get("tipo") for d in filas}
    grupos = defaultdict(list)
    for r in RecepcionBuzon.objects.filter(destino=destino["id"], actualizado__gte=desde):
        if r.detalle not in MOTIVOS_NORMALES and tipos.get(r.origen_id):
            grupos[tipos[r.origen_id]].append(r)
    problemas = []
    for tipo, recibos in sorted(grupos.items()):
        malos = [r for r in recibos if r.estado != "confirmada"]
        if len(recibos) >= minimo and len(malos) > len(recibos) / 2:
            motivo = Counter(r.detalle for r in malos).most_common(1)[0][0]
            problemas.append(f"{tipo}: {len(malos)} de {len(recibos)} no se publicaron ({motivo})")
    if not any(str(d.get("capturado") or "") >= timezone.localtime(desde).isoformat() for d in filas):
        problemas.append(f"no llegó ningún lead en {horas} horas")
    return problemas


def avisar_si_hay_perdida(destino, ruta):
    """Una alerta de Telegram al día como máximo; solo la carga de la web (no la base local)."""
    if not os.environ.get("DATABASE_URL"):
        return []
    from sitio.notificaciones import avisar_telegram
    problemas = revisar_salud(destino, ruta)
    marca = Path(settings.BASE_DIR) / "datos" / "alerta_buzon.txt"
    hoy = timezone.localdate().isoformat()
    if problemas and not (marca.is_file() and marca.read_text(encoding="utf-8").strip() == hoy):
        if avisar_telegram("🚨 ChambaTex está perdiendo leads:\n• " + "\n• ".join(problemas)):
            marca.write_text(hoy, encoding="utf-8")
    return problemas


REPONIBLES = ("pedido_sin_prenda", "texto_publicable_insuficiente", "perfil_protegido_o_moderado")


REPOSICION = datetime.fromisoformat("2026-12-23T07:28:00-05:00")


def reponer(destino, ruta, aplicar=False):
    """Reabre lo que se descartó por estas fallas y quita los avisos de «se busca personal» que salieron como servicio,
    para que la próxima carga los publique bien. Sin `aplicar` solo cuenta."""
    filas = {str(d["id"]): d for d in leer(ruta, None if destino.get("todos_los_nichos") else set(destino["nichos"]))}
    abrir, avisos = [], []
    invisibles = set(copias_sin_ficha().values_list("pk", flat=True))
    servicios = set(Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO, tipo=Aviso.Tipo.SERVICIO).values_list("pk", flat=True))
    for r in RecepcionBuzon.objects.filter(destino=destino["id"], origen_id__in=list(filas)):
        if r.estado == "descartada" and r.detalle in REPONIBLES:
            abrir.append(r.pk)
        elif r.estado == "confirmada" and r.tipo_objeto == "aviso" and r.objeto_id in invisibles:
            abrir.append(r.pk)
        elif r.estado == "confirmada" and r.tipo_objeto == "aviso" and filas[r.origen_id].get("tipo") == "taller":
            try:
                personal = completar(filas[r.origen_id])["tipo"] == "personal"
            except Descartar:
                continue
            if personal and r.objeto_id in servicios:
                abrir.append(r.pk)
                avisos.append(r.objeto_id)
    # solo los que creó el buzón y siguen visibles: lo que ocultó el equipo no se toca
    malos = Aviso.objects.filter(pk__in=avisos, tipo=Aviso.Tipo.SERVICIO, origen=Aviso.Origen.IMPORTADO,
                                 autor__isnull=True, estado=Aviso.Estado.ACTIVO)
    ocultos = set(Aviso.objects.filter(pk__in=avisos).exclude(estado=Aviso.Estado.ACTIVO).values_list("pk", flat=True))
    # los que ocultó la reposición del 23-12-2026 y volvieron a caer en su aviso viejo sí se reabren
    recibos = RecepcionBuzon.objects.filter(pk__in=abrir).exclude(
        tipo_objeto="aviso", objeto_id__in=ocultos, actualizado__lt=REPOSICION)
    from directorio.management.commands.importar_hipertex import fichas_del_buzon
    apagadas = Perfil.objects.filter(pk__in=fichas_del_buzon(), activo=False, oculto_por="sync", dueno__isnull=True)
    resultado = {"leads_por_reabrir": recibos.count(), "avisos_mal_puestos": malos.count(),
                 "fichas_por_encender": apagadas.count(), "aplicado": aplicar}
    if aplicar:
        with transaction.atomic():
            apagadas.update(activo=True, oculto_por="")
            malos.update(estado=Aviso.Estado.OCULTO)
            recibos.update(estado="pendiente", detalle="", intentos=0, tipo_objeto="", objeto_id=None)
    return resultado


def sin_usuarios():
    """(avisos, pedidos) visibles que solo tocó la carga: sin dueño, sin chats y sin contactos. Lo demás no se oculta."""
    return (Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO, estado=Aviso.Estado.ACTIVO, autor__isnull=True,
                                 conversaciones__isnull=True).filter(Q(perfil__isnull=True) | Q(perfil__dueno__isnull=True)),
            PedidoVisto.objects.filter(oculto=False, contactos__isnull=True))


def ocultar_mal_puestos(avisos, pedidos):
    """Oculta (no borra) y apaga la ficha importada que se queda sin ningún aviso visible."""
    fichas = set(avisos.exclude(perfil=None).values_list("perfil_id", flat=True))
    pedidos.update(oculto=True)
    avisos.update(estado=Aviso.Estado.OCULTO)
    con_aviso = Aviso.objects.filter(perfil_id__in=fichas, estado=Aviso.Estado.ACTIVO).values("perfil_id")
    Perfil.objects.filter(pk__in=fichas, activo=True, origen=Perfil.Origen.IMPORTADO, dueno__isnull=True,
                          resenas__isnull=True, reclamos__isnull=True, contactos__isnull=True,
                          conversaciones__isnull=True).exclude(  # con actividad de usuarios la ficha se queda
        pk__in=con_aviso).update(activo=False, oculto_por="sync")  # un anuncio nuevo la vuelve a encender


def corregir_tipos(destino, ruta, aplicar=False):
    """Percy 28-12-2026 (pedido 400, un taller publicado como cliente): si en el monitor se corrige el tipo de un lead ya
    publicado, se oculta el equivocado y su recibo vuelve a la cola para salir bien. Sin `aplicar` solo cuenta."""
    corregidos = tipos_corregidos()
    filas = {str(d["id"]): d for d in leer(ruta, None if destino.get("todos_los_nichos") else set(destino["nichos"]))
             if str(d["id"]) in corregidos}
    recibos = [r for r in RecepcionBuzon.objects.filter(destino=destino["id"], estado="confirmada",
                                                       tipo_objeto__in=("aviso", "pedido")) if r.origen_id in filas]
    libres_a, libres_p = sin_usuarios()
    puestos = {("aviso", pk): (tipo, cat) for pk, tipo, cat in libres_a.filter(
        pk__in=[r.objeto_id for r in recibos if r.tipo_objeto == "aviso"]).values_list("pk", "tipo", "categoria")}
    puestos.update({("pedido", pk): None for pk in libres_p.filter(
        pk__in=[r.objeto_id for r in recibos if r.tipo_objeto == "pedido"]).values_list("pk", flat=True)})
    malos = {"aviso": set(), "pedido": set()}
    for r in recibos:
        clave = (r.tipo_objeto, r.objeto_id)
        if clave not in puestos:
            continue
        try:
            regla = destino["tipos"].get(completar(filas[r.origen_id])["tipo"]) or {}
        except Exception:  # un lead raro no detiene la carga; `sincronizar` ya anota los suyos
            continue
        if regla.get("clase") == "pedido":
            bien = r.tipo_objeto == "pedido"
        elif regla.get("clase") == "aviso" and r.tipo_objeto == "aviso":
            tipo, categoria = puestos[clave]
            bien = tipo == regla.get("aviso") and categoria in ("", regla.get("categoria", ""))
        else:
            bien = regla.get("clase") != "aviso"
        if not bien:
            malos[r.tipo_objeto].add(r.objeto_id)
    # todos los leads de ese aviso, no solo el corregido: los hermanos quedarían apuntando a un aviso oculto
    abrir = RecepcionBuzon.objects.filter(destino=destino["id"], estado="confirmada").filter(
        Q(tipo_objeto="aviso", objeto_id__in=malos["aviso"]) | Q(tipo_objeto="pedido", objeto_id__in=malos["pedido"]))
    leads = abrir.count()
    if aplicar and leads:
        with transaction.atomic():
            ocultar_mal_puestos(Aviso.objects.filter(pk__in=malos["aviso"]), PedidoVisto.objects.filter(pk__in=malos["pedido"]))
            abrir.update(
                estado="pendiente", detalle="", intentos=0, tipo_objeto="", objeto_id=None)
    return {"avisos": sorted(malos["aviso"]), "pedidos": sorted(malos["pedido"]), "leads": leads, "aplicado": aplicar}


def guardar_originales(destino, ruta, maximo=40):
    """Percy 28-12-2026: el equipo valida cada pedido contra la imagen ORIGINAL del lead. Va al almacén privado (muestra
    celulares y nombres: /privado/ exige ser del equipo) como leads/pedido-<id>.webp y se borra cuando el pedido deja de
    verse. Devuelve cuántas guardó."""
    from directorio.management.commands.importar_hipertex import MINIATURAS
    almacen = storages["privado"]
    if hasattr(almacen, "listar"):
        hay = set(almacen.listar("leads"))
    else:
        if not settings.DEBUG and connection.vendor == "postgresql":  # base de la nube sin claves del Storage
            raise ImproperlyConfigured("Faltan las claves del Storage: la captura quedaría solo en la PC")
        hay = set(almacen.listdir("leads")[1]) if almacen.exists("leads") else set()
    visibles = set(PedidoVisto.recientes().values_list("pk", flat=True))
    for nombre in hay - {f"pedido-{pk}.webp" for pk in visibles}:
        almacen.delete(f"leads/{nombre}")
    filas = {str(d["id"]): d for d in leer(ruta, None if destino.get("todos_los_nichos") else set(destino["nichos"]))}
    puestas = 0
    for pk, origen in RecepcionBuzon.objects.filter(destino=destino["id"], estado="confirmada", tipo_objeto="pedido",
                                                    objeto_id__in=visibles).order_by("-actualizado").values_list("objeto_id", "origen_id"):
        nombre = f"pedido-{pk}.webp"
        if puestas >= maximo or nombre in hay or origen not in filas:
            continue
        d = filas[origen]
        url = f"whatsapp:{d['id']}" if d.get("red") == "whatsapp" else str(d.get("url") or "").split("?")[0].rstrip("/")
        clave = hashlib.sha1(url.encode()).hexdigest()[:16]
        archivo = next((a for e in (".jpg", ".jpeg", ".png", ".webp") if (a := MINIATURAS / (clave + e)).is_file()), None)
        if not url or not archivo:
            continue
        salida = BytesIO()
        try:
            with Image.open(archivo) as im:
                im.convert("RGB").save(salida, "WEBP", quality=85)
        except OSError:  # miniatura dañada: ese lead se queda con el enlace a su publicación
            continue
        almacen.save(f"leads/{nombre}", ContentFile(salida.getvalue()))
        hay.add(nombre)
        puestas += 1
    return puestas
