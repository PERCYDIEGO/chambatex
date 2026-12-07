"""Filtros laterales de Avisos según el tipo (Percy 07-12-2026: «como del directorio, tenía unos para talleres, otros
para personal y otros para máquinas»). Cada grupo es un enlace por opción con su conteo; el conteo de un grupo respeta
los demás filtros elegidos (no el suyo), como en el Directorio. Las opciones en 0 no se muestran."""
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from .models import Aviso

FECHAS = [("hoy", "Hoy", 0), ("3d", "Últimos 3 días", 2), ("7d", "Últimos 7 días", 6)]
# clave → (título, campo del valor, campo de la etiqueta | dict de etiquetas)
GRUPOS = {
    "categoria": ("Qué es", "categoria", dict(Aviso.Categoria.choices)),
    "tipo_maquina": ("Tipo de máquina", "tipo_maquina__slug", "tipo_maquina__nombre"),
    "marca": ("Marca", "marca", None),
    "estado_item": ("Estado", "estado_item", dict(Aviso.EstadoItem.choices)),
    "rubro": ("Rubro", "rubro__slug", "rubro__nombre"),
    "oficio": ("Oficio que buscan", "perfil__busca_personal__slug", "perfil__busca_personal__nombre"),
    "servicio": ("Servicio", "perfil__servicios__slug", "perfil__servicios__nombre"),
    "prenda": ("Prenda", "prenda__slug", "prenda__nombre"),
    "zona": ("Zona", "zona__slug", "zona__nombre"),
}
POR_TIPO = {
    Aviso.Tipo.VENTA: ["categoria", "tipo_maquina", "marca", "estado_item", "rubro", "zona", "fecha"],
    Aviso.Tipo.COMPRA: ["categoria", "tipo_maquina", "marca", "rubro", "zona", "fecha"],
    Aviso.Tipo.PERSONAL: ["oficio", "zona", "fecha"],
    Aviso.Tipo.SERVICIO: ["servicio", "zona", "fecha"],
    Aviso.Tipo.TRABAJO: ["zona", "fecha"],
    Aviso.Tipo.TALLER: ["prenda", "zona", "fecha"],
}
TODOS = ["zona", "fecha"]
CLAVES = set(GRUPOS) | {"fecha"}


def claves_de(tipo):
    return POR_TIPO.get(tipo, TODOS)


def _existe(clave, valor):
    """Council QA 07-12-2026: solo valores reales (si no, la URL pinta texto ajeno como chip: «Zona: Escribe al 9…»)."""
    if clave == "fecha":
        return valor in {v for v, _, _ in FECHAS}
    if len(valor) > 60:
        return False
    return Aviso.objects.filter(**{GRUPOS[clave][1]: valor}).exists()


def elegidos(get, tipo):
    """{clave: valor} de los filtros de ESTE tipo que vienen en la URL (los de otro tipo se ignoran). Un filtro que
    no aplica a la categoría elegida (marca con «Insumos», rubro con «Máquinas») se ignora: no se ve y no filtra."""
    sel = {c: get[c] for c in claves_de(tipo) if get.get(c) and _existe(c, get[c])}
    if sel.get("categoria") == "insumo":
        for c in ("tipo_maquina", "marca", "estado_item"):
            sel.pop(c, None)
    if sel.get("categoria") == "maquina":
        sel.pop("rubro", None)
    return sel


def _filtrar(qs, clave, valor):
    if clave == "fecha":
        dias = dict((v, d) for v, _, d in FECHAS).get(valor)
        if dias is None:
            return qs
        desde = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=dias)
        return qs.filter(creado__gte=desde)
    campo = GRUPOS[clave][1]
    return qs.filter(**{campo: valor}).distinct() if "__" in campo and "perfil__" in campo else qs.filter(**{campo: valor})


def aplicar(qs, get, tipo, excepto=None):
    for clave, valor in elegidos(get, tipo).items():
        if clave != excepto:
            qs = _filtrar(qs, clave, valor)
    return qs


def grupos(base, get, tipo):
    """[{clave, titulo, opciones:[{valor, etiqueta, n, activa}]}] para la barra lateral."""
    sel = elegidos(get, tipo)
    salida = []
    for clave in claves_de(tipo):
        if clave in ("tipo_maquina", "marca", "estado_item") and sel.get("categoria") == "insumo":
            continue
        if clave == "rubro" and sel.get("categoria") == "maquina":
            continue
        qs = aplicar(base, get, tipo, excepto=clave)
        if clave == "fecha":
            opciones = []
            for v, etiqueta, _ in FECHAS:
                n = _filtrar(qs, "fecha", v).count()
                if n or sel.get("fecha") == v:
                    opciones.append({"valor": v, "etiqueta": etiqueta, "n": n, "activa": sel.get("fecha") == v})
            salida.append({"clave": clave, "titulo": "Publicado", "opciones": opciones})
            continue
        titulo, campo, etiquetas = GRUPOS[clave]
        filas = (qs.exclude(**{campo: ""}).exclude(**{f"{campo}__isnull": True}).values(campo)
                 .annotate(n=Count("id", distinct=True)).order_by("-n"))
        if isinstance(etiquetas, str):
            top = list(filas[:12])
            nombres = dict(qs.filter(**{f"{campo}__in": [f[campo] for f in top] + ([sel[clave]] if sel.get(clave) else [])})
                           .values_list(campo, etiquetas).distinct())
        else:
            nombres = etiquetas or {}
        opciones = []
        for fila in (top if isinstance(etiquetas, str) else filas[:12]):
            v = fila[campo]
            opciones.append({"valor": v, "etiqueta": nombres.get(v, v) if nombres else v, "n": fila["n"],
                             "activa": sel.get(clave) == v})
        if sel.get(clave) and not any(o["activa"] for o in opciones):
            opciones.append({"valor": sel[clave], "etiqueta": nombres.get(sel[clave], sel[clave]) if nombres else sel[clave],
                             "n": 0, "activa": True})
        if len(opciones) > 1 or any(o["activa"] for o in opciones):
            salida.append({"clave": clave, "titulo": titulo, "opciones": opciones})
    return salida


def chips(gr):
    """Filtros activos para mostrarlos arriba con su ✕."""
    return [{"clave": g["clave"], "valor": o["valor"], "texto": f"{g['titulo']}: {o['etiqueta']}"}
            for g in gr for o in g["opciones"] if o["activa"]]
