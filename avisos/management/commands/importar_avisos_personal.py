"""Avisos «taller busca personal» desde datos/hipertex.json (Percy 19-11-2026: servicio = ficha, personal = aviso).

Corre DESPUÉS de `importar_hipertex` (necesita las fichas ya creadas):
- Cada publicación «se necesita costurero…» de un taller se vuelve un aviso aparte (tipo «Busca personal»), con su
  fecha y hora reales, el texto limpio (sin celulares ni nombres), la foto recortada y el enlace a la publicación.
  Vence a los 14 días de publicada (el puesto se cubre rápido). El WhatsApp pasa por la ficha (/contactar/).
- Marca la ficha con `da_servicio`: si el taller solo publicó avisos de personal, no sale en el listado de talleres.
- No toca fichas reclamadas (las maneja su dueño) ni avisos ocultados por moderación.
"""
import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from avisos.models import Aviso
from cuentas.models import normalizar_celular
from directorio.management.commands import importar_hipertex
from directorio.management.commands.importar_hipertex import (ENLACE_OK, FOTO_OK, MINIATURAS, foto_publicada, ref_privada,
                                                             subir_foto, texto_anuncio)
from directorio.models import Perfil

DIAS_VIGENCIA = 30  # Percy 09-12-2026: máquinas y personal se ven 30 días (los demás siguen en 7 por Aviso.vigentes)


def momento(fecha):
    """«2026-11-18 15:42» (hora de Lima) → datetime con zona; None si no se entiende."""
    try:
        f = datetime.strptime(str(fecha or "")[:16].replace("T", " "), "%Y-%m-%d %H:%M")
    except ValueError:
        try:
            f = datetime.strptime(str(fecha or "")[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return timezone.make_aware(f)


def titulo_aviso(perfil, texto):
    """La primera línea del propio anuncio («Necesito un remallador o rectero al destajo»); si es muy corta, se
    junta con la siguiente; si no hay texto, el puesto que se sabe de la ficha. Nunca el puesto de OTRO anuncio."""
    # en el título no va «WhatsApp (oculto)»: el número ya está tapado y para escribir está el botón
    texto = re.sub(r"[\s,.-]*\b(por\s+|al\s+|llamar\s+al\s+|comunicarse\s+al\s+)?(whats?app|wsp|wuasap|wasap|wassap|wuap|tlf|telf"
                   r"|cel(ular)?|n[uú]mero|info)?\s*[:.]?\s*\(oculto\)", "", texto or "", flags=re.I)
    texto = re.sub(r"[ \t#‪‬\-–(\[]*\(oculto\)[ \t)\]‬]*", " ", texto)  # «#(oculto)», «( (oculto) )»
    texto = re.sub(r"[ \t,.-]*\b(m[aá]s info|informaci[oó]n( a este n[uú]mero)?|info|c[ou]m[uo]nicarse|whats?app|wsp"
                   r"|solo wsp|llamar al|al)\s*[:.#]*\s*$", "", texto, flags=re.I | re.M)
    lineas = [l.strip(" .:¡!,-*_~") for l in texto.split("\n") if l.strip(" .:¡!,-*_~")]
    base = lineas[0] if lineas else ""
    if len(base) < 14 and len(lineas) > 1:
        base = f"{base}: {lineas[1]}"
    if len(base) < 8:
        puestos = [e.nombre.lower() for e in perfil.busca_personal.all()]
        base = ("Se busca " + ", ".join(puestos[:3])) if puestos else "Taller busca personal"
    base = base[0].upper() + base[1:]
    zona = perfil.zona.nombre if perfil.zona_id else ""
    if zona and zona.lower() not in base.lower():
        base = f"{base} en {zona}"
    return base if len(base) <= 90 else base[:87].rsplit(" ", 1)[0] + "…"


# Council privacidad 19-11-2026 (además de texto_anuncio de importar_hipertex): colas y cabeceras de Facebook con el
# nombre de alguien, y el número de puerta de las direcciones (muchos talleres son casas).
RE_COLA_FB = re.compile(r"(?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*\.?\s+){1,5}(?:desactivó los comentarios|está en\b|ha publicado en\b)"
                        r"|\bContenido de IA\b|\bdesactivó los comentarios\b")
RE_PUERTA = re.compile(r"\b((?:jr|jir[oó]n|av|avenida|calle|ca|psje|pasaje|prolong\w*)\.?\s+[^\d\n]{3,40}?)\s+(?:n[°º.]?\s*)?\d{2,5}\b"
                       r"|\b(?:mz|manzana)\.?\s*[a-z0-9]{1,3}\s*(?:,?\s*(?:lt|lote)\.?\s*\d{1,3})?", re.I)
# no se publica sin revisión (queda «Oculto por moderación» en el admin): discriminación por origen o apariencia
RE_REVISAR = re.compile(r"\b(cham[oa]s?|chamorr\w*|venezolan\w*|extranjer\w*|buena presencia|solo peruan\w*)\b", re.I)
# un cliente que pide servicio no es «busca personal»; y tiene que ser del rubro
RE_PIDE_SERVICIO = re.compile(r"\b(busco|necesito|se busca|requiero)\s+(un\s+)?(servicio|taller)\b", re.I)
RE_POSTULANTE = re.compile(
    r"\b(busco|buscando|quiero|deseo) (laborar|trabajar|empleo|chamba)\b|\bme ofrezco\b|"
    r"\bsi me dejan (su|sus) (n[uú]mero|tel[eé]fono|direcci[oó]n)\b", re.I)
RE_RUBRO = re.compile(r"(costur|remall|rect[aeio]|recub|destaj|polo|confecc|taller|prenda|habilit|baster|planch|cort[ae]|operari"
                      r"|maquin|atraca|bordad|estamp|jean|gamarra|textil|tela|overlock|collaret|tapet|pantal|casaca|buzo|blusa"
                      r"|camis|bolsill|cuell|ojal|muestr|patron|ayudante|aprendiz|empaque|doblad|acabad)", re.I)


def avisos_guardados(prefijo):
    """Todos los avisos importados de una vez: {origen_ref: aviso}. 13-12-2026: con 30 días son ~5,400 avisos y
    preguntar por cada uno (~0.1 s en la nube) llevaba la carga a 36-47 min, casi en el corte de 45."""
    guardados = {}
    for a in Aviso.objects.filter(origen_ref__startswith=prefijo):
        guardados.setdefault(a.origen_ref, a)
    return guardados


def sin_cambios(aviso, datos):
    """¿El aviso guardado ya tiene estos datos? Las relaciones se comparan por id: no consultan la BD."""
    for k, v in datos.items():
        if Aviso._meta.get_field(k).is_relation:
            if getattr(aviso, f"{k}_id") != (v.pk if v else None):
                return False
        elif getattr(aviso, k) != v:
            return False
    return True


def limpiar_extra(texto):
    m = RE_COLA_FB.search(texto or "")
    t = (texto or "")[:m.start()] if m else (texto or "")
    t = RE_PUERTA.sub(lambda x: x.group(1) or "", t)
    return t.strip(" \n,.;:-")


class Command(BaseCommand):
    help = "Crea avisos «Busca personal» con las publicaciones de talleres importadas del buscador de Hipertex"

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(Path(settings.BASE_DIR) / "datos" / "hipertex.json"))
        parser.add_argument("--miniaturas", default=str(MINIATURAS))
        parser.add_argument("--max-fotos", type=int, default=0,
                            help="OCR de a lo más N fotos por corrida (0 = todas); el resto en la siguiente (memoria, 19-11-2026)")
        # Percy 25-11-2026: solo lo de los últimos 7 días (la tarea pasa --dias 7)
        parser.add_argument("--dias", type=int, default=0, help="Solo talleres con anuncio en los últimos N días (0 = todos)")

    def handle(self, *args, **o):
        importar_hipertex._PUBLICADAS = None  # la lista de fotos de la web se pide de nuevo en cada corrida
        filas = [f for f in json.loads(Path(o["archivo"]).read_text(encoding="utf-8")) if f.get("tipo") == "taller"]
        if not any("da_servicio" in f for f in filas):
            self.stdout.write(self.style.WARNING("El archivo no separa servicio y personal (exportación vieja): no se hace nada."))
            return
        if o["dias"]:
            desde = (timezone.localdate() - timedelta(days=o["dias"])).isoformat()
            filas = [f for f in filas if str(f.get("ultimo") or "")[:10] >= desde
                     or any(str(p.get("fecha") or "")[:10] >= desde for p in f.get("personal") or [])]
        limite = timezone.now() - timedelta(days=DIAS_VIGENCIA)
        carpeta = Path(o["miniaturas"])
        cajas = self._ocr(filas, carpeta, o["max_fotos"])  # fuera de cualquier transacción (council QA)
        n = {"creados": 0, "actualizados": 0, "sin_cambios": 0, "duplicados": 0, "solo_personal": 0, "revision": 0,
             "descartados": 0, "postulantes": 0, "postulantes_ocultados": 0}
        # 25-11-2026: las fichas se leen de 500 en 500, no una consulta por taller (cada una son ~0.1 s en la nube)
        refs = {id(f): ref_privada(f"hipertex:taller:{f.get('clave') or normalizar_celular(f.get('tel'))}") for f in filas}
        lista, perfiles = sorted(set(refs.values())), {}
        for i in range(0, len(lista), 500):
            for p in Perfil.objects.filter(origen_ref__in=lista[i:i + 500]).select_related("zona").prefetch_related(
                    "busca_personal").order_by("pk"):
                perfiles.setdefault(p.origen_ref, p)
        guardados = avisos_guardados("hx:")
        refs_nuevos = set()
        for f in filas:
            perfil = perfiles.get(refs[id(f)])
            if perfil is None or perfil.reclamado:
                continue
            # 1) fotos primero (suben al Storage); 2) la BD en una transacción corta por taller
            listos = []
            for p in f.get("personal") or []:
                cuando = momento(p.get("fecha"))
                if cuando is None or cuando < limite:
                    continue
                crudo = str(p.get("texto") or "")
                if RE_POSTULANTE.search(crudo):
                    n["postulantes"] += 1
                    continue
                if RE_PIDE_SERVICIO.search(crudo) or not RE_RUBRO.search(crudo):
                    n["descartados"] += 1
                    continue
                texto = limpiar_extra(texto_anuncio(crudo))
                nombre = str(p.get("img") or "")
                foto = subir_foto(nombre, carpeta, cajas.get(nombre))
                # sin OCR en esta corrida (tanda llena) no se sube: subir_foto exige cajas; queda para la próxima
                if not texto and not foto:
                    continue
                url = str(p.get("url") or "").split("?")[0]
                url = url if ENLACE_OK.match(url) else ""
                clave = url or nombre or texto[:90]  # lo más estable primero (council QA)
                ref = "hx:" + hashlib.sha1(clave.encode()).hexdigest()[:40]
                refs_nuevos.add(ref)
                datos = {"autor": None, "tipo": Aviso.Tipo.PERSONAL, "origen": Aviso.Origen.IMPORTADO,
                         "titulo": titulo_aviso(perfil, texto or ""), "detalle": (texto or "Mira la foto del anuncio.")[:1200],
                         "zona": perfil.zona, "creado": cuando, "vence": cuando + timedelta(days=DIAS_VIGENCIA),
                         "enlace": url, "foto": foto}
                if ref in guardados and sin_cambios(guardados[ref], datos):
                    n["sin_cambios"] += 1
                    continue
                listos.append((cuando, crudo, ref, datos))
            da = bool(f.get("da_servicio"))
            if not listos and perfil.da_servicio == da:  # nada que escribir: ni siquiera se abre la transacción
                n["solo_personal"] += not da
                continue
            with transaction.atomic():
                if perfil.da_servicio != da:
                    perfil.da_servicio = da
                    perfil.save(update_fields=["da_servicio"])
                n["solo_personal"] += not da
                for cuando, crudo, ref, datos in listos:
                    if (Aviso.objects.filter(perfil=perfil, creado=cuando, titulo=datos["titulo"],
                                             detalle=datos["detalle"], estado=Aviso.Estado.ACTIVO)
                            .exclude(origen_ref=ref).exists()):
                        n["duplicados"] += 1
                        continue
                    aviso = Aviso.objects.filter(origen_ref=ref).first()
                    if aviso is None:
                        revisar = bool(RE_REVISAR.search(crudo))
                        n["revision"] += revisar
                        Aviso.objects.create(origen_ref=ref, perfil=perfil, **datos,
                                             estado=Aviso.Estado.OCULTO if revisar else Aviso.Estado.ACTIVO)
                        n["creados"] += 1
                    else:  # no cambia de ficha ni de estado (si moderación lo ocultó, sigue oculto)
                        zona = datos.pop("zona")
                        # 25-11-2026: solo se guarda si algo cambió (en la nube cada guardado son ~0.1 s)
                        if aviso.zona_id == (zona.pk if zona else None) and all(getattr(aviso, k) == v for k, v in datos.items()):
                            n["sin_cambios"] += 1
                            continue
                        for k, v in datos.items():
                            setattr(aviso, k, v)
                        aviso.zona = zona
                        aviso.save()
                        n["actualizados"] += 1
        ocultos = Aviso.objects.filter(tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO,
                                       estado=Aviso.Estado.ACTIVO).exclude(origen_ref__in=refs_nuevos).filter(
            Q(detalle__icontains="busco laborar") | Q(detalle__icontains="busco trabajar")
            | Q(detalle__icontains="busco empleo") | Q(detalle__icontains="busco chamba")
            | Q(detalle__icontains="me ofrezco"))
        n["postulantes_ocultados"] = ocultos.update(estado=Aviso.Estado.OCULTO)
        self.stdout.write(self.style.SUCCESS(
            f"Avisos de personal: creados {n['creados']} ({n['revision']} para revisar en el admin), actualizados "
            f"{n['actualizados']} (sin cambios {n['sin_cambios']}), duplicados {n['duplicados']}, descartados {n['descartados']} (no son de personal o del rubro), "
            f"postulantes {n['postulantes']}; talleres que solo "
            f"buscan personal (fuera del listado de talleres): {n['solo_personal']}; postulantes mal importados ocultos {n['postulantes_ocultados']}"))

    def _ocr(self, filas, carpeta, maximo=0):
        """OCR en una pasada de las fotos que faltan limpiar (recorta nombres y comentarios; sin OCR no se publica).
        Con `maximo`, solo esa cantidad: la PC se queda sin memoria con cientos de fotos (19-11-2026)."""
        nombres = {str(p.get("img") or "") for f in filas for p in f.get("personal") or []}
        nombres = {n for n in nombres if FOTO_OK.match(n) and (carpeta / n).is_file()
                   and not foto_publicada(f"anuncios/{n.rsplit('.', 1)[0]}.webp")}
        if not nombres:
            return {}
        from directorio.fotos_anuncio import ocr_cajas

        pendientes = sorted(nombres)
        if maximo:
            self.stdout.write(f"Fotos sin limpiar: {len(pendientes)}; en esta corrida: {min(maximo, len(pendientes))}")
            pendientes = pendientes[:maximo]
        return {Path(r).name: c for r, c in ocr_cajas([str(carpeta / n) for n in pendientes]).items()}