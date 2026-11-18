"""Importa fichas «sin reclamar» desde datos/hipertex.json (ver scripts/exportar_hipertex.py).

- No guarda el celular: solo su huella, para que el dueño pueda reclamar la ficha.
- No muestra el nombre de la persona: la ficha se titula «Taller de polos en SJL».
- Se puede correr varias veces: actualiza por clave y no duplica.
- La clave de origen (celular o perfil de red social) tampoco se guarda: solo su huella (`ref_privada`).
"""
import hashlib
import hmac
import json
import re
from datetime import date
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from cuentas.models import hash_celular, normalizar_celular
from directorio.models import Especialidad, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, TipoMaquina, Zona

# Taller que «busca personal»: con qué especialidad, según las máquinas que menciona
MAQUINA_A_ESPECIALIDAD = {"recta": "rectista", "remalladora": "remalladora", "recubridora": "recubierto",
                          "tapetera": "tapetera-collareta", "collaretera": "tapetera-collareta",
                          "cortadora-vertical": "cortador", "cortadora-circular": "cortador",
                          "plancha-industrial": "planchador", "bordadora": "bordador"}


ENLACE_OK = re.compile(r"^https://(www\.)?(facebook\.com/groups/[\w.\-]+/posts/\d+/?|tiktok\.com/@[\w.\-]+/video/\d+)$")


def ref_privada(clave):
    """Huella HMAC de la clave de origen: sirve para no duplicar al reimportar sin guardar el celular ni el usuario."""
    return "hipertex:" + hmac.new(settings.HUELLA_KEY.encode(), clave.encode(), hashlib.sha256).hexdigest()[:40]


def enlaces_validos(lista):
    """Solo posts públicos de grupos de Facebook y videos de TikTok (nunca grupos de WhatsApp), máximo 3."""
    salida = []
    for e in (lista or [])[:3]:
        url = str((e or {}).get("url") or "")
        if ENLACE_OK.match(url):
            red = "tiktok" if "tiktok.com" in url else "facebook"
            fecha = str(e.get("fecha") or "")[:10]
            try:
                date.fromisoformat(fecha)
            except ValueError:
                fecha = ""
            salida.append({"url": url, "red": red, "fecha": fecha})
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
        parser.add_argument("--solo-con-celular", action="store_true", help="Omitir fichas sin celular (no se podrán reclamar)")

    @transaction.atomic
    def handle(self, *args, **o):
        filas = json.loads(Path(o["archivo"]).read_text(encoding="utf-8"))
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
            perfil.nombre = perfil.nombre or ("Taller importado" if f["tipo"] == "taller" else "Proveedor importado")
            perfil.celular_huella = hash_celular(cel) if len(cel) == 9 else ""
            if nuevo:
                perfil.slug = ""
            perfil.anuncios = min(int(f.get("anuncios") or 0), 32000)
            try:
                perfil.ultimo_anuncio = date.fromisoformat(f.get("ultimo") or "")
            except ValueError:
                perfil.ultimo_anuncio = None
            perfil.redes = ",".join(r for r in f.get("redes", []) if r in Perfil.REDES)[:40]
            perfil.enlaces = enlaces_validos(f.get("enlaces"))
            perfil.save()
            perfil.prendas.set({p for p in (encontrar(prendas, x) for x in f.get("prendas", [])) if p})
            servs = {s for s in (encontrar(servicios, x) for x in f.get("servicios", [])) if s}
            vende = {r for r in (encontrar(rubros, x) for x in f.get("servicios", [])) if r}
            if perfil.tipo == "proveedor" and vende and not servs:  # solo vende máquinas, telas o insumos: es una tienda
                perfil.tipo = "tienda"
                perfil.save(update_fields=["tipo"])
            perfil.servicios.set(servs)
            perfil.rubros.set(vende if perfil.tipo == "tienda" else [])
            maqs = {m for m in (encontrar(maquinas, x) for x in f.get("maquinas", [])) if m}
            for m in maqs:
                MaquinaPerfil.objects.get_or_create(perfil=perfil, tipo=m)
            perfil.maquinas.exclude(tipo__in=maqs).delete()  # las que ya no salen en sus anuncios
            esp = {MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in maqs} - {None}
            perfil.busca_personal.set(especialidades.filter(slug__in=esp) if f.get("busca_personal") else [])
            # sin zona, prendas ni servicios la ficha no ayuda a nadie: queda oculta hasta que la reclamen
            con_datos = bool(perfil.zona_id or perfil.prendas.exists() or perfil.servicios.exists()
                             or perfil.rubros.exists())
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
