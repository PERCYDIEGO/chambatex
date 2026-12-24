"""Una publicación = un aviso (Percy 24-12-2026). Regla única para todas las vías que importan (fichas, personal, buzón):
hasta ese día cada una miraba solo lo suyo y comparaba el texto original con el ya limpio, así que nunca coincidían."""
import re
import unicodedata
from collections import defaultdict

from avisos.models import Aviso


def normal(texto):
    t = "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if unicodedata.category(c) != "Mn")
    t = re.sub(r"\(oculto\)|\d[\d \-]{6,}\d", " ", t)
    t = re.sub(r"^\s*\w{4,12}\.com\b", "", t).replace("ver mas", "")
    return re.sub(r"\W+", " ", t).strip()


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


class Indice:
    """Avisos ya guardados, leídos de una sola vez: la carga no pregunta a la base aviso por aviso."""

    def __init__(self, avisos):
        self.ref, self.enlace, self.texto = defaultdict(list), defaultdict(list), defaultdict(list)
        for a in avisos:
            self.anotar(a)

    def anotar(self, a):
        self.ref[a.origen_ref].append(a)
        if a.enlace:
            self.enlace[limpio(a.enlace)].append(a)
        self.texto[(a.perfil_id, a.tipo, normal(a.detalle))].append(a)

    def buscar(self, *, ref, enlace, texto, perfil_id, tipo):
        """El aviso de esta publicación o None: misma huella, mismo enlace con el mismo texto, o el mismo texto de la
        misma ficha pegado en otro grupo. Primero el activo; si solo hay uno oculto, ese (no se vuelve a publicar)."""
        c = self.ref.get(ref, []) + [a for a in self.enlace.get(limpio(enlace), []) if mismo_anuncio(a.detalle, texto)]
        n = normal(texto)
        if perfil_id and len(n) >= 40:  # «Busco costurera» a secas no prueba que sea el mismo anuncio
            c += self.texto.get((perfil_id, tipo, n), [])
        return min(c, key=lambda a: (a.estado != Aviso.Estado.ACTIVO, a.perfil_id != perfil_id, a.perfil_id is None),
                   default=None)
