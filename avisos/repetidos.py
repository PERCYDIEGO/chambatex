"""Una publicación = un aviso (Percy 24-12-2026). Regla única para todas las vías que importan (fichas, personal, buzón):
hasta ese día cada una miraba solo lo suyo y comparaba el texto original con el ya limpio, así que nunca coincidían."""
import re
import unicodedata
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from avisos.models import Aviso


MARCA_OCR = "[Texto de la imagen]"
VENTANA_REPETIDOS = timedelta(days=7)


def normal(texto):
    t = "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if unicodedata.category(c) != "Mn")
    t = re.sub(r"\(oculto\)|\d[\d \-]{6,}\d", " ", t)
    t = re.sub(r"^\s*\w{4,12}\.com\b", "", t).replace("ver mas", "")
    t = re.sub(r"\W+", " ", t).strip()
    # Facebook a veces pega el texto dos veces: se corta donde el texto vuelve a empezar.
    if len(t) >= 60:
        for i in range(20, len(t) - 20):
            m = min(60, len(t) - i)
            if t[i:i + m] == t[:m]:
                return t[:i].strip()
        # un final añadido («…info») no cambia el anuncio: se compara con el tramo largo
        for n in range(60, 20, -1):
            if t.endswith(t[:n]):
                return t[:n].strip()
    return t


def mismo_anuncio(a, b):
    """¿Dos textos de un MISMO enlace son el mismo anuncio? En una publicación puede haber otro anuncio en los comentarios."""
    corto, largo = sorted((normal(a), normal(b)), key=len)
    if not corto:
        return False
    if corto == largo or len(corto) >= 25 and corto[:60] in largo:
        return True
    palabras = set(corto.split())
    return len(palabras) >= 6 and len(palabras & set(largo.split())) / len(palabras) >= .8


def limpio(enlace):
    return (enlace or "").split("?")[0].rstrip("/")


def _nombre_foto(foto):
    """Nombre base de la foto (sin extensión ni ruta) para comparar duplicados."""
    if not foto:
        return ""
    return (foto or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1].rsplit(".", 1)[0]


class Indice:
    """Avisos ya guardados, leídos de una sola vez: la carga no pregunta a la base aviso por aviso."""

    def __init__(self, avisos, ocr_por_aviso=None):
        self.ref, self.enlace, self.texto = defaultdict(list), defaultdict(list), defaultdict(list)
        self.ocr = defaultdict(list)
        self.foto = defaultdict(list)
        self.por_ficha = defaultdict(list)
        self.ocr_por_aviso = ocr_por_aviso if ocr_por_aviso is not None else {}
        for a in avisos:
            self.anotar(a)

    def anotar(self, a):
        self.ref[a.origen_ref].append(a)
        self.por_ficha[(a.perfil_id, a.tipo)].append(a)
        if a.enlace:
            self.enlace[limpio(a.enlace)].append(a)
        # índice por foto: misma imagen + mismo perfil = posible duplicado
        if a.foto:
            self.foto[(a.perfil_id, a.tipo, _nombre_foto(a.foto))].append(a)
        texto, marca, ocr = a.detalle.partition(MARCA_OCR)
        firmas = set(self.ocr_por_aviso.get(a.pk, ()))
        if marca and (firma := normal(ocr)):
            firmas.add(firma)
        if firmas:
            for firma in firmas:
                self.ocr[(a.perfil_id, a.tipo, firma)].append(a)
        else:
            self.texto[(a.perfil_id, a.tipo, normal(texto))].append(a)

    def buscar(self, *, ref, enlace, texto, perfil_id, tipo, cuando=None, ocr="", foto=""):
        """La misma publicación, o un aviso de la misma ficha repetido dentro de una semana.
        Nueva regla: misma foto + mismo perfil = duplicado."""
        cuando = cuando or timezone.now()
        c = list(self.ref.get(ref, ())) if ref else []
        c += [a for a in self.enlace.get(limpio(enlace), ())
              if abs(a.creado - cuando) <= VENTANA_REPETIDOS and mismo_anuncio(a.detalle, texto)]
        # NUEVA REGLA: misma foto + mismo perfil = duplicado
        if foto and perfil_id:
            c += [a for a in self.foto.get((perfil_id, tipo, _nombre_foto(foto)), ())
                  if abs(a.creado - cuando) <= VENTANA_REPETIDOS]
        n = normal(texto)
        if perfil_id:
            por_contenido = list(self.ocr.get((perfil_id, tipo, ocr), ())) if ocr else []
            if len(n) >= 40 and (not ocr or n == ocr):  # un pie de foto sin su OCR no identifica el aviso
                por_contenido += self.texto.get((perfil_id, tipo, n), ())
            c += [a for a in por_contenido if abs(a.creado - cuando) <= VENTANA_REPETIDOS]
            if not c and len(n.split()) >= 8:
                c = [a for a in self.por_ficha[(perfil_id, tipo)]
                     if abs(a.creado - cuando) <= VENTANA_REPETIDOS and mismo_anuncio(a.detalle, texto)]
        return min(c, key=lambda a: (a.estado != Aviso.Estado.ACTIVO, a.perfil_id != perfil_id, a.perfil_id is None),
                   default=None)
