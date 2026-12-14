"""Buscador de Avisos (Percy 13-12-2026: «coloco busco personal y no filtra nada»).

Antes exigía la frase exacta en el título o el detalle: «busco personal» daba 6 de 2173, «rectista gamarra» daba 0 y en
Clientes no se aplicaba. Ahora:
1. lo que nombra un TIPO de aviso («busco personal», «busco taller», «vendo…») elige ese tipo, igual que su pastilla;
2. el resto se busca palabra por palabra (todas deben estar), sin importar tildes ni plural, en el texto, la zona, el
   oficio, el servicio, la prenda, la máquina y la marca."""
import re
import unicodedata

from django.db.models import Q

from .models import Aviso

T = Aviso.Tipo
_BUSCA = (r"(?:(?:se|estoy|estamos)\s+)?(?:busco|busca|buscan|buscamos|buscando|necesito|necesita|necesitan|necesitamos|"
          r"solicito|solicita|requiere|quiero)")
_ART = r"\s+(?:a\s+)?(?:(?:una?|unos|unas|mas)\s+)?"
# Personas, no máquinas: «remalladora», «recubridora», «cortadora» y «bordadora» son ambiguas y no eligen tipo.
_PERSONA = (r"(?:costurer[oa]s?|rectistas?|recter[oa]s?|remallador(?:es)?|remalladoristas?|recubridor(?:es)?|"
            r"recubridoristas?|maquinistas?|operari[oa]s?|ayudantes?|habilitador(?:es)?|cortador(?:es)?|"
            r"planchador(?:es)?|muestristas?|bordador(?:es)?)")
# frase → tipo. Mismas palabras que las pastillas: «Busco taller» son los clientes; «busco chamba» ve a quienes contratan.
INTENCIONES = [(re.compile(p), t) for p, t in (
    (rf"\b{_BUSCA}\s+comprar\b|^compro\b", T.COMPRA),
    (rf"\b{_BUSCA}{_ART}personal\b|^personal$", T.PERSONAL),
    (rf"\b{_BUSCA}{_ART}(?:chamba|trabajo|empleo)\b|^(?:chamba|trabajo|empleo)$", T.PERSONAL),
    (rf"\b{_BUSCA}{_ART}(?:taller(?:es)?|clientes?)\b|^clientes?$", T.TALLER),
    (r"\bofrezco\s+(?:mi\s+)?trabajo\b", T.TRABAJO),
    (r"\bofrezco\s+(?:un\s+|mi\s+|mis\s+)?servicios?\b", T.SERVICIO),
    (r"^(?:se\s+)?vend[oe]n?\b|^en\s+venta$", T.VENTA),
    (rf"\b{_BUSCA}{_ART}(?P<queda>{_PERSONA})\b", T.PERSONAL),  # «busco costurera»: la palabra se sigue buscando
)]
VACIAS = set("a al con de del el en la las los o para por que se su un una unos unas y mi mis me soy quien haga hagan hacer "
             "quiero estoy estamos buscando busco busca buscan buscamos necesito necesita necesitan necesitamos solicito "
             "solicita".split())
VACIAS_PEDIDO = re.compile(r"^(?:confecci\w*|taller(?:es)?|urgente|prendas?|clientes?|pedidos?)$")
_LETRAS = {"a": "[aáAÁ]", "e": "[eéEÉ]", "i": "[iíIÍ]", "o": "[oóOÓ]", "u": "[uúüUÚÜ]", "n": "[nñNÑ]"}
_NO_LETRA = "[^a-zA-Z0-9áéíóúüñÁÉÍÓÚÜÑ]"


def plano(texto):
    """Minúsculas y sin tildes, con el mismo largo que el original (para poder recortarlo)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in unicodedata.normalize("NFC", texto or "")).lower()


def interpretar(q):
    """(tipo | None, lo que queda por buscar): «Busco personal remalladora» → ("personal", "remalladora")."""
    q = re.sub(r"\s+", " ", unicodedata.normalize("NFC", q or "")).strip()
    for patron, tipo in INTENCIONES:
        m = patron.search(plano(q))
        if m:
            desde = m.start("queda") if "queda" in patron.groupindex else m.end()
            resto = (q[:m.start()] + " " + q[desde:]).split()
            while resto and not palabras(resto[0]):  # «en Ate» → «Ate»
                resto.pop(0)
            while resto and not palabras(resto[-1]):
                resto.pop()
            return tipo, " ".join(resto)
    return None, q


def palabras(q):
    return [p for p in re.findall(r"[a-z0-9]+", plano(q)) if p not in VACIAS][:6]


def nombra_persona(q):
    """«busco costurera»: nombra a la persona (en la portada eso sigue yendo al Directorio)."""
    return bool(INTENCIONES[-1][0].search(plano(q)))


def patron(palabra):
    """Expresión que entienden Postgres, SQLite y Python. Siempre desde el inicio de una palabra; las de hasta 4 letras,
    la palabra entera o su plural («casa» no es «casaca», «Ate» no es «late», «polos» sí es «polo»)."""
    if len(palabra) > 5 and re.search(r"[lnrdj]es$", palabra):  # cortadores → cortador, confecciones → confeccion
        palabra = palabra[:-2]
    elif len(palabra) > 4 and palabra.endswith("s"):
        palabra = palabra[:-1]
    cuerpo = f"(^|{_NO_LETRA})" + "".join(_LETRAS.get(c, c) for c in palabra)
    return f"{cuerpo}([sS]|[eE][sS])?({_NO_LETRA}|$)" if len(palabra) <= 4 else cuerpo


def sugerir(q):
    """La búsqueda con sus errores de tipeo corregidos, o "" si no hay nada parecido («remalladra» → «remalladora»)."""
    from difflib import get_close_matches

    from directorio.models import Especialidad, Prenda, Servicio, TipoMaquina, Zona
    vocab = set("busco personal taller trabajo chamba ofrezco vendo costurera remalladora recta maquina".split())
    for modelo in (Especialidad, Prenda, Servicio, TipoMaquina, Zona):
        for nombre in modelo.objects.values_list("nombre", flat=True):
            vocab.update(p for p in re.findall(r"[a-z]+", plano(nombre)) if len(p) > 3)
    cambio, salida = False, []
    for p in re.findall(r"[a-z0-9]+", plano(q)):
        if len(p) > 3 and p not in vocab and p not in VACIAS:
            parecida = get_close_matches(p, sorted(vocab), n=1, cutoff=0.8)
            if parecida:
                p, cambio = parecida[0], True
        salida.append(p)
    return " ".join(salida) if cambio else ""


def filtrar(qs, q):
    """Avisos que tienen TODAS las palabras. Los datos de la ficha solo cuentan en el tipo al que corresponden."""
    from directorio.models import Especialidad, Perfil, Servicio

    from .filtros import PALABRAS_OFICIO
    if not palabras(q):  # «%», «😀» o «de»: no hay qué buscar; nunca mostrar todo como si coincidiera
        return qs.none()
    for p in palabras(q):
        rx = patron(p)
        oficios = Especialidad.objects.filter(Q(nombre__iregex=rx) | Q(sinonimos__iregex=rx))
        # ayudante y muestrista solo por el texto del aviso, igual que el filtro «Oficio que buscan»
        pide = Perfil.objects.filter(busca_personal__in=oficios.exclude(slug__in=PALABRAS_OFICIO)).values("pk")
        sabe = Perfil.objects.filter(Q(especialidad__in=oficios) | Q(otros_oficios__in=oficios)).values("pk")
        servicios = Servicio.objects.filter(Q(nombre__iregex=rx) | Q(sinonimos__iregex=rx))
        da = Perfil.objects.filter(servicios__in=servicios).values("pk")
        f = (Q(titulo__iregex=rx) | Q(detalle__iregex=rx) | Q(zona__nombre__iregex=rx) | Q(prenda__nombre__iregex=rx)
             | Q(marca__iregex=rx) | Q(tipo_maquina__nombre__iregex=rx) | Q(rubro__nombre__iregex=rx)
             | Q(tipo=T.PERSONAL, perfil__in=pide) | Q(tipo=T.TRABAJO, perfil__in=sabe) | Q(tipo=T.SERVICIO, perfil__in=da))
        if p in ("maquina", "maquinas"):
            f |= Q(categoria=Aviso.Categoria.MAQUINA)
        qs = qs.filter(f)
    # ids ya resueltos: el panel de filtros hace un conteo por opción y no debe repetir la búsqueda de texto en cada uno
    return qs.filter(pk__in=list(qs.order_by().values_list("pk", flat=True)))


def palabras_pedido(q):
    """Sin el relleno del pedido: «que haga polos urgente» → ["polos"]."""
    return [p for p in palabras(q) if not VACIAS_PEDIDO.match(p)]


def coincide_pedido(pedido, q):
    """Pedido de cliente visto en grupos: solo tiene prendas y zona."""
    texto = f"{pedido.prendas} · {pedido.zona.nombre if pedido.zona_id else ''}"
    return bool(palabras(q)) and all(re.search(patron(p), texto, re.I) for p in palabras_pedido(q))
