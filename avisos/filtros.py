"""Filtros laterales de Avisos según el tipo (Percy 07-12-2026: «como del directorio, tenía unos para talleres, otros
para personal y otros para máquinas»; luego «más dinámicos, como teníamos antes en directorio, que pueda filtrar marca
y tipo de máquina»).

Es el mismo panel del Directorio: casillas que se aplican al marcar (sin recargar) con el número de cada opción. En
los grupos de casillas se puede marcar más de una («Recta» o «Remalladora»); el conteo de un grupo respeta los demás
filtros elegidos (no el suyo). «Recta» incluye a sus hijos (recta automática, electrónica…). En «Clientes» (avisos
«Busco taller») se suman los pedidos vistos en grupos (PedidoVisto), con los mismos filtros de prenda, zona y fecha.
"""
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.text import slugify

from .models import Aviso

FECHAS = [("hoy", "Hoy", 0), ("3d", "Últimos 3 días", 2), ("7d", "Últimos 7 días", 6)]
# Percy 13-12-2026 («la totalidad, porque confunde»): sin «14 días». La portada y Avisos cuentan todo lo vigente; un enlace
# viejo con ?fecha=14d se ignora y muestra el total.
# clave → (título, campo del valor, campo de la etiqueta | dict de etiquetas, varias)
GRUPOS = {
    "categoria": ("Qué es", "categoria", dict(Aviso.Categoria.choices), False),
    "tipo_maquina": ("Tipo de máquina", "tipo_maquina__slug", "tipo_maquina__nombre", True),
    "marca": ("Marca", "marca", None, True),
    "estado_item": ("Estado", "estado_item", dict(Aviso.EstadoItem.choices), False),
    "rubro": ("Rubro", "rubro__slug", "rubro__nombre", True),
    "oficio": ("Oficio que buscan", "perfil__busca_personal__slug", "perfil__busca_personal__nombre", True),
    # Percy 07-12-2026: «en busco trabajo no te olvides los filtros de remallador, rectista, muestrista, habilitador»
    "sabe": ("Oficio", "perfil__especialidad__slug", "perfil__especialidad__nombre", True),
    "servicio": ("Servicio", "perfil__servicios__slug", "perfil__servicios__nombre", True),
    "prenda": ("Prenda", "prenda__slug", "prenda__nombre", True),
    "zona": ("Zona", "zona__slug", "zona__nombre", True),
}
NEUTRO = {"categoria": "Todo", "estado_item": "Nueva o usada", "fecha": "Cualquier fecha"}
POR_TIPO = {
    Aviso.Tipo.VENTA: ["categoria", "tipo_maquina", "marca", "estado_item", "rubro", "zona", "fecha"],
    Aviso.Tipo.COMPRA: ["categoria", "tipo_maquina", "marca", "rubro", "zona", "fecha"],
    Aviso.Tipo.PERSONAL: ["oficio", "zona", "fecha"],
    Aviso.Tipo.SERVICIO: ["servicio", "zona", "fecha"],
    Aviso.Tipo.TRABAJO: ["sabe", "zona", "fecha"],
    Aviso.Tipo.TALLER: ["prenda", "zona", "fecha"],
}
TODOS = ["zona", "fecha"]
FILTROS_NO_APLICAN = {
    Aviso.Categoria.MAQUINA: ("rubro",),
    Aviso.Categoria.INSUMO: ("tipo_maquina", "marca", "estado_item"),
    Aviso.Categoria.ROPA: ("tipo_maquina", "marca", "estado_item", "rubro"),
}
# Percy 07-12-2026 («¿nadie busca ayudante o habilitador?»): oficios que se piden sin nombrar máquina. El taller los
# tiene en busca_personal, pero solo cuentan los avisos que los NOMBRAN (si no, salen todos los avisos del taller).
PALABRAS_OFICIO = {"ayudante-de-costura": ("habilit", "ayudant"), "muestrista": ("muestrist",)}
# Percy 12-12-2026: oficios que ofrecen los maquinistas (tipo TRABAJO) - muchos avisos importados no tienen perfil
# así que buscamos en el texto del aviso: rectista, remallador, muestrista, habilitador, overlock, planchador, corte...
# 13-12-2026: las claves son slugs reales de Especialidad (si no, salían opciones repetidas o con el slug a la vista) y
# siempre tuplas: ("planchad") sin coma es un texto, se recorre letra por letra y el filtro traía todos los avisos.
PALABRAS_SABE = {
    "rectista": ("rectist", " recta"),
    "remalladora": ("remallad", "overlock"),
    "muestrista": ("muestrist",),
    "ayudante-de-costura": ("habilitad", "ayudant"),
    "planchador": ("planchad",),
    "cortador": ("cortador",),
    "bordador": ("bordador",),
    "control-de-calidad": ("control de calidad",),
    "encargado-de-taller": ("encargad", "jefe de taller"),
}


def _q_texto(slug):
    q = Q()
    for palabra in PALABRAS_OFICIO[slug]:
        q |= Q(titulo__icontains=palabra) | Q(detalle__icontains=palabra)
    return q


def _q_oficio(valores):
    """Ayudante y muestrista: por el texto del aviso (no dependen de la ficha, que la sincronización rehace)."""
    q = Q()
    for v in valores:
        q |= _q_texto(v) if v in PALABRAS_OFICIO else Q(perfil__busca_personal__slug=v)
    return q


def _q_sabe(valores):
    """Oficios que ofrece maquinista (tipo TRABAJO): muchos avisos importados no tienen perfil,
    así que buscamos en el texto del aviso igual que PALABRAS_OFICIO."""
    q = Q()
    for v in valores:
        q |= Q(perfil__especialidad__slug=v) | Q(perfil__otros_oficios__slug=v)
        for palabra in PALABRAS_SABE.get(v, ()):
            q |= Q(titulo__icontains=palabra) | Q(detalle__icontains=palabra)
    return q
VISIBLES = 6  # opciones a la vista por grupo; el resto tras «Ver más» (mismo panel del Directorio)


def claves_de(tipo):
    return POR_TIPO.get(tipo, TODOS)


def varias(clave):
    return clave != "fecha" and GRUPOS[clave][3]


SOLO = "~solo"  # Percy 09-12-2026: «Remalladora» sin decir los hilos (dentro del grupo)


def _existe(clave, valor):
    """Council QA 07-12-2026: solo valores reales (si no, la URL pinta texto ajeno como chip: «Zona: Escribe al 9…»)."""
    if clave == "fecha":
        return valor in {v for v, _, _ in FECHAS}
    if clave == "categoria":  # vale aunque aún no tenga avisos: si no, el filtro se ignora y sale otra cosa
        return valor in Aviso.Categoria.values
    if len(valor) > 60:
        return False
    from directorio.models import Prenda, Zona
    if clave == "zona":
        return Zona.objects.filter(slug=valor).exists()
    if clave == "prenda":
        return Prenda.objects.filter(slug=valor).exists()
    if clave == "marca":
        return Aviso.objects.filter(marca__iexact=valor).exists()
    if clave == "oficio" and valor in PALABRAS_OFICIO:
        return True
    if clave == "sabe":
        from directorio.models import Especialidad
        return Especialidad.objects.filter(slug=valor).exists()
    if clave == "tipo_maquina":  # Percy 09-12-2026: «Recta» ya no tiene avisos propios (todos en sus hijos) y no filtraba
        from directorio.models import TipoMaquina
        return TipoMaquina.objects.filter(slug=valor.removesuffix(SOLO)).exists()
    return Aviso.objects.filter(**{GRUPOS[clave][1]: valor}).exists()


def elegidos(get, tipo):
    """{clave: [valores]} de los filtros de ESTE tipo que vienen en la URL (los de otro tipo se ignoran). Un filtro que
    no aplica a la categoría elegida (marca con «Insumos», rubro con «Máquinas») se ignora: no se ve y no filtra."""
    sel = {}
    for c in claves_de(tipo):
        crudos = [v.strip().title() if c == "marca" else v for v in get.getlist(c)]
        vals = [v for v in dict.fromkeys(crudos) if v and _existe(c, v)]
        if vals:
            sel[c] = vals if varias(c) else vals[:1]
    cat = (sel.get("categoria") or [None])[0]
    for c in FILTROS_NO_APLICAN.get(cat, ()):
        sel.pop(c, None)
    return sel


def _desde(valor):
    dias = dict((v, d) for v, _, d in FECHAS).get(valor)
    if dias is None:
        return None
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=dias)


def _filtrar(qs, clave, valores):
    if clave == "fecha":
        desde = _desde(valores[0])
        return qs.filter(creado__gte=desde) if desde else qs
    campo = GRUPOS[clave][1]
    if clave == "tipo_maquina":  # «Recta» trae a sus hijos (recta automática, electrónica…); «remalladora~solo» = sin variante
        solos = [v.removesuffix(SOLO) for v in valores if v.endswith(SOLO)]
        padres = [v for v in valores if not v.endswith(SOLO)]
        # Percy 09-12-2026: «Recta» + «Recta automática» marcadas a la vez = solo la variante (si no, salían mecánicas)
        from directorio.models import TipoMaquina
        con_hija = set(TipoMaquina.objects.filter(slug__in=padres, padre__isnull=False).values_list("padre__slug", flat=True))
        con_hija |= {v.removesuffix(SOLO) for v in valores if v.endswith(SOLO)}
        padres = [v for v in padres if v not in con_hija]
        return qs.filter(Q(tipo_maquina__slug__in=padres) | Q(tipo_maquina__padre__slug__in=padres) | Q(tipo_maquina__slug__in=solos))
    if clave == "oficio":
        return qs.filter(_q_oficio(valores)).distinct()
    if clave == "sabe":  # oficio principal u otro oficio que también hace; busca también en texto (avisos importados sin perfil)
        return qs.filter(_q_sabe(valores)).distinct()
    if clave == "marca":
        q = Q()
        for v in valores:
            q |= Q(marca__iexact=v)
        return qs.filter(q)
    qs = qs.filter(**{f"{campo}__in": valores})
    return qs.distinct() if campo.startswith("perfil__") else qs


def aplicar(qs, get, tipo, excepto=None):
    for clave, valores in elegidos(get, tipo).items():
        if clave != excepto:
            qs = _filtrar(qs, clave, valores)
    return qs


# --- pedidos de clientes vistos en grupos (solo en «Clientes») -----------------------------------------------------

def _slugs_prenda(pedido, prendas):
    lista = pedido.lista_prendas
    lista = lista() if callable(lista) else lista
    return {prendas[s] for s in (slugify(p) for p in lista) if s in prendas}


def pedidos_filtrados(get, excepto=None, base=None):
    """Pedidos contactables (PedidoVisto) con los filtros de Clientes: zona y fecha en la base; prenda en Python
    (el pedido guarda el texto «polos, shorts»). Devuelve (lista, mapa slug→slug de prendas)."""
    from directorio.models import Prenda

    from .models import PedidoVisto
    sel = elegidos(get, Aviso.Tipo.TALLER)
    qs = base if base is not None else PedidoVisto.contactables()
    if "zona" in sel and excepto != "zona":
        qs = qs.filter(zona__slug__in=sel["zona"])
    if "fecha" in sel and excepto != "fecha":
        desde = _desde(sel["fecha"][0])
        if desde:
            qs = qs.filter(publicado__gte=desde)
    prendas = {s: s for s in Prenda.objects.values_list("slug", flat=True)}
    filas = list(qs.select_related("zona"))
    if "prenda" in sel and excepto != "prenda":
        quiero = set(sel["prenda"])
        filas = [p for p in filas if _slugs_prenda(p, prendas) & quiero]
    q = (get.get("q") or "").strip()[:80]
    if q:  # Percy 13-12-2026: en Clientes el buscador no filtraba nada
        from .buscador import coincide_pedido
        filas = [p for p in filas if coincide_pedido(p, q)]
    return filas, prendas


def ids_pedidos(get):
    return [p.pk for p in pedidos_filtrados(get)[0]]


def _sumar_pedidos(clave, opciones_n, get, fechas=False):
    """Suma a {valor: n} lo de los pedidos vistos, respetando los demás filtros."""
    filas, prendas = pedidos_filtrados(get, excepto=clave)
    if fechas:
        for v, _, _ in FECHAS:
            d = _desde(v)
            opciones_n[v] = opciones_n.get(v, 0) + sum(1 for p in filas if p.publicado >= d)
        return {}
    nombres = {}
    for p in filas:
        if clave == "zona" and p.zona_id:
            opciones_n[p.zona.slug] = opciones_n.get(p.zona.slug, 0) + 1
            nombres[p.zona.slug] = p.zona.nombre
        elif clave == "prenda":
            for s in _slugs_prenda(p, prendas):
                opciones_n[s] = opciones_n.get(s, 0) + 1
    return nombres


# --- panel ---------------------------------------------------------------------------------------------------------

def grupos(base, get, tipo):
    """[{clave, titulo, varias, neutro, opciones:[{valor, etiqueta, n, activa}]}] para el panel de filtros."""
    sel = elegidos(get, tipo)
    cat = (sel.get("categoria") or [None])[0]
    con_pedidos = tipo == Aviso.Tipo.TALLER
    salida = []
    for clave in claves_de(tipo):
        if clave in FILTROS_NO_APLICAN.get(cat, ()):
            continue
        activos = sel.get(clave, [])
        qs = aplicar(base, get, tipo, excepto=clave)
        if clave == "fecha":
            cuenta = {v: qs.filter(creado__gte=_desde(v)).count() for v, _, _ in FECHAS}
            if con_pedidos:
                _sumar_pedidos("fecha", cuenta, get, fechas=True)
            opciones = [{"valor": v, "etiqueta": e, "n": cuenta[v], "activa": v in activos}
                        for v, e, _ in FECHAS if cuenta[v] or v in activos]
            if opciones:
                salida.append({"clave": clave, "titulo": "Publicado", "varias": False, "neutro": NEUTRO["fecha"],
                               "opciones": opciones, "hay_activa": bool(activos), "extra": 0})
            continue
        titulo, campo, etiquetas, multi = GRUPOS[clave]
        hijos = {}
        if clave == "tipo_maquina":  # se cuenta por el tipo principal: «Recta» = recta + sus hijos
            cuenta, nombres = {}, {}
            for slug, nombre, padre, padre_nombre in (qs.exclude(tipo_maquina__isnull=True)
                                                      .values_list("tipo_maquina__slug", "tipo_maquina__nombre",
                                                                   "tipo_maquina__padre__slug", "tipo_maquina__padre__nombre")):
                clave_t, nombre_t = (padre, padre_nombre) if padre else (slug, nombre)
                cuenta[clave_t] = cuenta.get(clave_t, 0) + 1
                nombres[clave_t] = nombre_t
                if padre:  # Percy 09-12-2026: «no veo la categoría recta automática» → variantes bajo su tipo
                    hijos.setdefault(padre, {})
                    hijos[padre][slug] = hijos[padre].get(slug, 0) + 1
                    nombres[slug] = nombre
            if activos:  # un tipo «hijo» que vino en la URL (recta-electronica) se muestra con su nombre
                from directorio.models import TipoMaquina
                nombres.update(dict(TipoMaquina.objects.filter(slug__in=activos).values_list("slug", "nombre")))
        elif clave == "oficio":
            cuenta = {}
            slugs = set(qs.exclude(perfil__busca_personal__isnull=True).values_list("perfil__busca_personal__slug", flat=True))
            for slug in slugs | set(PALABRAS_OFICIO):
                n = qs.filter(_q_oficio([slug])).distinct().count()
                if n:
                    cuenta[slug] = n
            from directorio.models import Especialidad
            nombres = dict(Especialidad.objects.filter(slug__in=list(cuenta) + list(activos)).values_list("slug", "nombre"))
        elif clave == "sabe":  # cada aviso cuenta en su oficio principal y en los otros que también hace
            from directorio.models import Especialidad
            por_aviso = {}
            for pk, principal, otro in qs.values_list("pk", "perfil__especialidad__slug", "perfil__otros_oficios__slug"):
                por_aviso.setdefault(pk, set()).update(x for x in (principal, otro) if x)
            cuenta = {}
            for oficios in por_aviso.values():
                for o in oficios:
                    cuenta[o] = cuenta.get(o, 0) + 1
            # Percy 12-12-2026: los avisos importados de maquinistas (TRABAJO) casi no tienen perfil: contar también
            # por el texto del aviso (rectista, remallador, muestrista...). Un aviso sin perfil solo cuenta en el
            # oficio que nombra; uno con perfil sigue contando en el suyo (no se duplica).
            slugs_sabe = set(PALABRAS_SABE) | set(cuenta) | set(activos)
            for slug in slugs_sabe:
                n = qs.filter(_q_sabe([slug])).distinct().count()
                if n:
                    cuenta[slug] = n
            nombres = dict(Especialidad.objects.filter(slug__in=list(cuenta) + list(activos)).values_list("slug", "nombre"))
            for v in activos:  # un oficio filtrado que no salió sigue visible con 0
                nombres.setdefault(v, v.replace("-", " ").capitalize())
        else:
            filas = (qs.exclude(**{campo: ""}).exclude(**{f"{campo}__isnull": True}).values(campo)
                     .annotate(n=Count("id", distinct=True)))
            cuenta = {}
            for f in filas:
                v = f[campo].strip().title() if clave == "marca" else f[campo]
                cuenta[v] = cuenta.get(v, 0) + f["n"]
            if isinstance(etiquetas, str):
                nombres = dict(qs.filter(**{f"{campo}__in": list(cuenta)}).values_list(campo, etiquetas).distinct())
            else:
                nombres = dict(etiquetas or {})
            if con_pedidos and clave in ("zona", "prenda"):
                nombres.update(_sumar_pedidos(clave, cuenta, get))
                if clave == "prenda":
                    from directorio.models import Prenda
                    nombres.update(dict(Prenda.objects.filter(slug__in=list(cuenta)).values_list("slug", "nombre")))
            if clave == "zona" and activos:
                from directorio.models import Zona
                nombres.update(dict(Zona.objects.filter(slug__in=activos).values_list("slug", "nombre")))
        ordenadas = sorted(cuenta.items(), key=lambda x: (-x[1], str(nombres.get(x[0], x[0]))))
        opciones = []
        for v, n in ordenadas:
            # Percy 09-12-2026: grupo desplegable («Recta» → mecánica / automática); abierto si él o una variante está marcada
            sub = sorted(hijos.get(v, {}).items(), key=lambda x: (-x[1], nombres.get(x[0], x[0])))
            abierto = v in activos or any(h in activos for h, _ in sub)
            opciones.append({"valor": v, "etiqueta": nombres.get(v, v), "n": n, "activa": v in activos,
                             "grupo": bool(sub), "abierto": abierto})
            resto = n - sum(nh for _, nh in sub)
            if sub and (resto > 0 or v + SOLO in activos):  # los que no dicen la variante: el grupo cuadra sin inventar
                sub = sub + [(v + SOLO, resto)]
                nombres[v + SOLO] = "Sin decir los hilos" if v == "remalladora" else "Sin decir cuál"
                abierto = abierto or v + SOLO in activos
                opciones[-1]["abierto"] = abierto
            def corta(h, padre=nombres.get(v, v)):  # dentro del grupo: «4 hilos (mellicera)», no «Remalladora 4 hilos…»
                e = nombres.get(h, h)
                return (e[len(padre):].strip()[:1].upper() + e[len(padre):].strip()[1:]) if e.lower().startswith(padre.lower() + " ") else e
            for h, nh in sub:
                opciones.append({"valor": h, "etiqueta": corta(h), "completa": nombres.get(h, h), "n": nh, "activa": h in activos, "hija": True,
                                 "padre_etiqueta": nombres.get(v, v), "padre": v, "abierto": abierto})
        padres, padre_extra = -1, False
        for o in opciones:  # se pliega por tipo principal: las variantes siguen a su padre (no empujan a Recubridora)
            padres += 0 if o.get("hija") else 1
            if not o.get("hija"):
                padre_extra = padres >= 8 and not o["activa"] and not any(
                    h["activa"] for h in opciones if h.get("padre_etiqueta") == o["etiqueta"])
            o["extra"] = padre_extra  # la variante sigue a su padre: se pliegan o se ven juntos
        ya = {o["valor"] for o in opciones}
        cuenta = {**cuenta, **{h: n for d in hijos.values() for h, n in d.items()}}
        for v in activos:
            if v not in cuenta and v not in ya:
                opciones.append({"valor": v, "etiqueta": nombres.get(v, v), "n": 0, "activa": True})
        if len(opciones) > 1 or activos:
            salida.append({"clave": clave, "titulo": titulo, "varias": multi, "neutro": NEUTRO.get(clave, "Todos"),
                           "opciones": opciones, "hay_activa": bool(activos),
                           "ayuda": "Incluye los oficios que también hacen" if clave == "sabe" else "",
                           "extra": sum(1 for o in opciones if o.get("extra"))})
    return salida


def chips(gr, get):
    """Filtros activos arriba, uno por valor, cada uno con el enlace que quita SOLO ese valor."""
    salida = []
    for g in gr:
        for o in g["opciones"]:
            if not o["activa"]:
                continue
            def igual(k, v):  # ?marca=juki también se quita con el chip «Juki»
                return k == g["clave"] and (v.strip().title() if k == "marca" else v) == o["valor"]
            resto = [(k, v) for k in get for v in get.getlist(k) if k not in ("pagina", "conteo") and not igual(k, v)]
            etiqueta = (f"{o['padre_etiqueta']} ({o['etiqueta'].lower()})" if str(o["valor"]).endswith(SOLO)
                        else o.get("completa") or o["etiqueta"])
            salida.append({"clave": g["clave"], "valor": o["valor"], "texto": f"{g['titulo']}: {etiqueta}",
                           "quitar": "?" + urlencode(resto)})
    return salida
