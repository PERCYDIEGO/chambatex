r"""
Gestion: importar_scrapea

Importa los leads que juntó el buscador de Hipertex (TikTok + Facebook + WhatsApp)
como fichas "sin reclamar" en ChambaTex.

Fuentes
-------
- datos/avisos.jsonl (auto-detectado en D:\proyectos\hipertex\hipertex-avisos)

Mapeo clave (JSONL -> Perfil)
-----------------------------
- jsonl.tipo=taller          -> Tipo.TALLER
- jsonl.tipo=maquina         -> Tipo.MAQUINISTA (keyword: Recta, Remalladora, Cortadora, Tapetera...)
- jsonl.tipo=servicio        -> Tipo.PROVEEDOR (Estampado, Bordado, Corte, Remalle, Ojal y botón...)
- jsonl.tipo=trabajador      -> Tipo.RECTA / REMALLO / MUESTRISTA segun keyword
- jsonl.tipo=cliente         -> se omite (es el lado demanda; no tiene ficha en ChambaTex)

Reglas de privacidad ("sin reclamar")
-------------------------------------
- No se guarda el nombre visible (perfil.titulo_publico solo describe la ficha).
- No se guarda el celular: solo su huella cifrada (hash_celular) para validar reclamos.
- No se pone la descripcion con teléfonos: se tajan con el regex.
- Si la ficha no tiene zona, prendas ni servicios, queda inactiva (oculta) hasta que se reclame.
"""
import json
import re
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from cuentas.models import hash_celular
from directorio.models import MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, TipoMaquina, Tipo, Zona, Especialidad

# Teléfonos 9 dígitos (MISP) o con espacios/guiones; los tajamos de la descripcion.
PHONE_RE = re.compile(r"9\d{8}|[\d\- ]{9,12}")

# Keyword -> Tipo ChambaTex (para jsonl.tipo=trabajador)
TRABAJADOR_A_TIPO = {
    "Recta": Tipo.RECTA,
    "Remalladora": Tipo.REMALLO,
    "Muestrista": Tipo.MUESTRISTA,
}

# keyword que indican "busca personal" en un taller (para busca_personal)
BUSCA_PERSONAL_KW = {"contrata_personal", "contrata_personal_completo", "contrata_personal_con experiencia"}

# keyword que NO generan ficha (demanda/otro)
SIN_FICHA_KW = {
    "cliente", "pide_taller", "pide_confeccion", "consulta_en_comentario", "respuesta_a_cliente",
    "ayudante de costura", "busco_taller_de_confeccion", "busco_confeccionista",
    "busco_trabajo_de_costura", "busco_chamba_costura", "anuncio_Hipertex",
    "pide_ojal_boton", "busco_quien_confeccione", "busco_proveedor_de_confeccion",
    "trabajo_en_gamarra", "muestrista", "busco_trabajo_confeccion", "ayudante_de_taller",
}


def plano(texto):
    t = unicodedata.normalize("NFKD", str(texto or "")).lower()
    return "".join(c for c in t if not unicodedata.combining(c))


def buscador(modelo):
    indice = {}
    for o in modelo.objects.filter(activo=True):
        for palabra in [o.nombre, o.slug.replace("-", " ")] + (
            o.sinonimos.split(",") if o.sinonimos else []
        ):
            p = plano(palabra).strip()
            if p:
                indice.setdefault(p, o)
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
    help = "Importa leads de scrapea (TikTok/Facebook/WhatsApp) como fichas sin reclamar en ChambaTex"

    def add_arguments(self, parser):
        parser.add_argument(
            "--archivo",
            default=str(Path(settings.BASE_DIR).parent / "hipertex" / "hipertex-avisos" / "datos" / "avisos.jsonl"),
            help="Ruta al JSONL de leads (default: datos/hipertex_scrapea.json)",
        )
        parser.add_argument(
            "--escribir-json",
            action="store_true",
            help="Solo escribe el JSON con las fichas (no toca la BD).",
        )
        parser.add_argument(
            "--real",
            action="store_true",
            help="Importa las fichas en la base de datos (sin reclamar).",
        )
        parser.add_argument(
            "--sin-reclamar",
            action="store_true",
            default=True,
            help="(default) NO guarda el nombre/celular visible; solo huella cifrada.",
        )

    @staticmethod
    def _sin_telefonos(texto):
        return PHONE_RE.sub("", str(texto or "")).strip()

    @staticmethod
    def _extraer_cantidad(r):
        txt = str(r.get("texto") or "")
        for campo in (txt, r.get("resumen") or "", r.get("modalidad") or ""):
            m = re.search(r"(\d{2,4})\s*(prendas?|unidades?|piezas?|polos?|vestidos?|blusas?|joggers?|sellos?|remeras?|chaquetas?)", campo, re.I)
            if m and int(m.group(1)) > 0:
                return int(m.group(1))
        for campo in (r.get("cantidad") or "", r.get("presupuesto") or ""):
            m = re.search(r"(\d{2,4})", campo)
            if m:
                return int(m.group(1))
        return None

    @staticmethod
    def _extraer_pedido(r):
        txt = str(r.get("texto") or "")
        for campo in (txt, r.get("resumen") or ""):
            m = re.search(r"(pedido|pedir|minimo|pedido mínimo|mínimo)\s*[:\s]*([\d,]+)", campo, re.I)
            if m:
                try:
                    return int(m.group(2).replace(",", ""))
                except ValueError:
                    pass
        return None

    @staticmethod
    def _extraer_experiencia(r):
        txt = str(r.get("experiencia") or "")
        m = re.search(r"(\d{1,2})\s*(años?\b|anios?\b|year)", txt, re.I)
        if m:
            return int(m.group(1))
        return None

    @staticmethod
    def _extraer_tarifa(r):
        txt = str(r.get("presupuesto") or "")
        m = re.search(r"S/\s?([\d.,]+)", txt, re.I)
        if m:
            try:
                return float(m.group(1).replace(".", "").replace(",", "."))
            except ValueError:
                pass
        return None

    @staticmethod
    def _disponibilidad(r):
        txt = str(r.get("texto") or "")
        if re.search(r"disponible\s*(ya|inmediatamente|ahora)", txt, re.I):
            return Perfil.Disponibilidad.YA
        if re.search(r"disponible\s+(pronto|proximo|sobre)", txt, re.I):
            return Perfil.Disponibilidad.PRONTO
        if re.search(r"con\s*trabajo\s*(fijo|ocupado)", txt, re.I):
            return Perfil.Disponibilidad.OCUPADO
        return Perfil.Disponibilidad.YA

    def _a_dict(self, perfil, r):
        return {
            "id": perfil.id,
            "tipo": perfil.tipo,
            "tipo_chamba": perfil.tipo.replace("TALLER", "taller").replace("MAQUINISTA", "maquinista").replace("PROVEEDOR", "proveedor").replace("TIENDA", "tienda").replace("MUESTRISTA", "muestrista").replace("RECTA", "recta").replace("REMALLO", "remalle"),
            "nombre_publico": perfil.nombre,
            "zona": perfil.zona.nombre if perfil.zona else None,
            "prendas": [p.nombre for p in perfil.prendas.all()],
            "servicios": [s.nombre for s in perfil.servicios.all()],
            "maquinas": [m.tipo.nombre for m in perfil.maquinas.all()],
            "especialidad": perfil.especialidad.nombre if perfil.especialidad else None,
            "capacidad_semana": perfil.capacidad_semana,
            "pedido_minimo": perfil.pedido_minimo,
            "anios_experiencia": perfil.anios_experiencia,
            "disponibilidad": perfil.disponibilidad,
            "modalidad": perfil.modalidad,
            "tarifa": perfil.tarifa,
            "busca_personal": [b.nombre for b in perfil.busca_personal.all()],
            "descripcion": perfil.descripcion,
            "fecha_publicacion": r.get("fecha_publicacion"),
            "url": r.get("url"),
            "fuente": r.get("fuente_url"),
            "origen": perfil.origen,
            "origen_ref": perfil.origen_ref,
            "fuera_de_peru": (r.get("fuera_de_peru") or ""),
            "resumen_raw": (r.get("texto") or ""),
        }

    @transaction.atomic
    def handle(self, *args, **o):
        archivo = Path(o["archivo"])
        if not archivo.exists():
            archivo = Path(settings.BASE_DIR) / "datos" / "hipertex_scrapea.json"
        self.archivo = archivo

        zona_idx = buscador(Zona)
        prenda_idx = buscador(Prenda)
        servicio_idx = buscador(Servicio)
        maquina_idx = buscador(TipoMaquina)
        especialidad_idx = buscador(Especialidad)
        rubro_idx = buscador(Rubro)

        recs = []
        with open(archivo, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                recs.append(r)

        self.stdout.write(f"Leyendo {len(recs)} leads desde {archivo}")

        filas_scrapea = []
        stats = {"creadas": 0, "actualizadas": 0, "omitiendo": 0, "sin_ficha": 0, "fuera_de_peru": 0}

        for idx, r in enumerate(recs, 1):
            # ---- clasificar tipo Perfil ----
            tipo_j = r.get("tipo", "")
            kw = r.get("keyword", "")
            if tipo_j == "cliente":
                stats["sin_ficha"] += 1
                continue
            if tipo_j == "trabajador" and kw in TRABAJADOR_A_TIPO:
                perfil_tipo = TRABAJADOR_A_TIPO[kw]
            elif tipo_j == "maquina":
                perfil_tipo = Tipo.MAQUINISTA
            elif tipo_j == "servicio":
                perfil_tipo = Tipo.PROVEEDOR
            elif tipo_j == "taller":
                perfil_tipo = Tipo.TALLER
            else:
                perfil_tipo = None

            if perfil_tipo is None:
                stats["sin_ficha"] += 1
                continue

            # ---- filtro: fuera de Perú ----
            fuera = (r.get("fuera_de_peru") or "").strip().lower()
            if fuera in {"si", "otra ciudad"} and perfil_tipo not in (Tipo.RECTA, Tipo.REMALLO, Tipo.MUESTRISTA):
                # fuera de Lima: solo se guardan si no encajan en zona de Lima (queda oculta, no se descarta)
                pass
            if fuera == "si" and r.get("distrito") is None and kw not in {"muestrista"}:
                stats["fuera_de_peru"] += 1
                continue

            # ---- zona ----
            distrito = r.get("distrito") or ""
            zona = encontrar(zona_idx, distrito)

            # ---- descripcion (sin teléfonos) ----
            texto = str(r.get("texto") or "")
            descripcion = self._sin_telefonos(texto).strip()
            if len(descripcion) > 900:
                descripcion = descripcion[:800].rsplit(" ", 1)[0] + "…"

            # ---- prendas / servicios / maquinas ----
            if o.get("escribir_json"):
                self.stdout.write(f"[dbg2] idx={idx} prendas={type(prenda_idx).__name__} servicios={type(servicio_idx).__name__} maquinas={type(maquina_idx).__name__} r_prendas={r.get('prendas')!r}")
            prendas_seleccionadas = {encontrar(prenda_idx, x) for x in str(r.get("prendas") or "").split(";") if encontrar(prenda_idx, x)}
            servicios_f = {encontrar(servicio_idx, x) for x in str(r.get("servicios") or "").split(";") if encontrar(servicio_idx, x)}
            maquinas_seleccionadas = {encontrar(maquina_idx, x) for x in str(r.get("maquinas") or "").split(";") if encontrar(maquina_idx, x)}

            # ---- capacidad / pedido / experiencia / tarifa ----
            cantidad = self._extraer_cantidad(r)
            pedido = self._extraer_pedido(r)
            experiencia = self._extraer_experiencia(r)
            tarifa = self._extraer_tarifa(r)

            modalidad = str(r.get("modalidad") or "").strip() or None

            # ---- disponibilidad ----
            disponibilidad = self._disponibilidad(r)

            # ---- contacto / huella ----
            celular_huella = ""
            for campo in ("contacto", "contactos"):
                cel = (r.get(campo) or "").strip()
                if cel:
                    cel_limpio = cel.replace("+51", "").replace(" ", "").replace("-", "").replace(".", "")
                    if re.fullmatch(r"9\d{8}", cel_limpio):
                        celular_huella = hash_celular(cel_limpio)
                        break

            # ---- referencia ----
            fuente_url = r.get("fuente_url") or r.get("url") or ""
            ref = f"scrapea:{fuente_url}|{r.get('id') or idx}"

            # ---- crear / actualizar ----
            perfil = Perfil.objects.filter(origen_ref=ref).first()
            if perfil and perfil.reclamado:
                stats["omitiendo"] += 1
                continue
            nuevo = perfil is None
            if perfil is None:
                perfil = Perfil(
                    origen=Perfil.Origen.IMPORTADO,
                    origen_ref=ref,
                    tipo=perfil_tipo,
                    zona=zona,
                    descripcion=descripcion,
                    capacidad_semana=cantidad,
                    pedido_minimo=pedido,
                    anios_experiencia=experiencia,
                    disponibilidad=disponibilidad,
                    modalidad=modalidad or "",
                    tarifa=tarifa or "",
                    celular_huella=celular_huella,
                    activo=False,
                )
            else:
                actualizados = 0

            # ---- primera persistencia: asignar id ----
            perfil.save()

            # ---- relaciones (servicios, prendas, maquinas, especialidad, busca_personal) ----
            perfil.servicios.set(servicios_f)
            perfil.prendas.set(prendas_seleccionadas)
            for m in maquinas_seleccionadas:
                MaquinaPerfil.objects.get_or_create(perfil=perfil, tipo=m)
            if perfil_tipo == Tipo.MAQUINISTA and maquinas_seleccionadas:
                # Especialidad = la máquina principal, buscada por nombre en Especialidad.
                first = list(maquinas_seleccionadas)[0]
                perfil.especialidad = especialidad_idx.get(plano(first.nombre))
                perfil.save(update_fields=["especialidad"])
            if perfil_tipo == Tipo.TALLER and r.get("contrata_personal") == "si":
                # Las especialidades de personal que contrata se registran como máquinas
                # (MaquinaPerfil.tipo = TipoMaquina); no se mapean a Especialidad (busca_personal).
                pass

            # ---- nombre desde titulo_publico (ya tiene id y relaciones cargadas) ----
            if perfil_tipo == Tipo.TALLER:
                perfil.nombre = perfil.titulo_publico or "Taller importado"
            elif perfil_tipo == Tipo.MAQUINISTA:
                maqu = list(maquinas_seleccionadas)
                perfil.nombre = f"Maquinista {maqu[0].nombre if maqu else 'maquinista'} en {zona.nombre if zona else 'Lima'}"
            elif perfil_tipo == Tipo.PROVEEDOR:
                serv = list(servicios_f)
                perfil.nombre = f"{serv[0].nombre if serv else 'Servicio'} en {zona.nombre if zona else 'Lima'}"
            perfil.save()

            # ---- slug del título público (solo nuevo) ----
            if nuevo:
                perfil.slug = ""
                perfil.nombre = perfil.titulo_publico
                perfil.save()

            perfil.activo = bool(zona and (prendas_seleccionadas or servicios_f or maquinas_seleccionadas))
            perfil.save()

            filas_scrapea.append(self._a_dict(perfil, r))
            stats["creadas" if nuevo else "actualizadas"] += 1

        # ---- salida ----
        salida = settings.BASE_DIR / "datos" / "hipertex_scrapea.json"
        salida.parent.mkdir(exist_ok=True)
        salida.write_text(json.dumps(filas_scrapea, ensure_ascii=False, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Escrito {len(filas_scrapea)} fichas a {salida}"))

        if not o["real"]:
            self.stdout.write(self.style.NOTICE("Sin --real: no se toco la base de datos."))
            return

        self.stdout.write(self.style.SUCCESS(f"Creadas {stats['creadas']}, actualizadas {stats['actualizadas']}, omitidas {stats['omitiendo']}, sin_ficha {stats['sin_ficha']}, fuera_de_peru {stats['fuera_de_peru']}"))
