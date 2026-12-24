"""«Para ti»: lo nuevo que le sirve a cada cuenta desde su última visita (Percy 03-12-2026, «ok» a la propuesta
de alertas: de 17 usuarios solo 1 volvió después de su primer día; la web tiene que darles una razón para volver).

- Taller / proveedor: clientes que buscan taller (pedidos vistos en grupos + pedidos publicados aquí), de sus prendas.
- Maquinista: talleres que buscan personal de su oficio.
- Tienda / particular: gente que busca comprar máquinas o insumos.
- Cliente / marca: talleres y servicios que se ofrecen.
- Con ficha propia: cuántas personas vieron su ficha y tocaron su WhatsApp esta semana.

Coherente con lo que se cobra (memorias chambatex-pedidos-con-cupo y chambatex-monetizar-avisos-personal): aquí solo
se CUENTA y se enlaza; escribir al cliente sigue gastando el cupo semanal, y con la «Alerta al toque» de S/ 5 el
maquinista recibe avisos durante el día y el resumen por WhatsApp (gratis: un aviso al día en el celular).
Qué coincide y en qué orden: sitio/recomendar.py (14-12-2026).
"""
from datetime import timedelta

from django.db.models import F
from django.utils import timezone

DIAS_MAX = 7          # nunca se cuenta más atrás: es la misma ventana de todo lo traído del buscador
MAX_ITEMS = 20        # por sección en la página (council: con 6 se perdían las demás al marcar visto)
CACHE_SEG = 300       # contador de la campanita


def _plano(texto):
    import re
    return re.sub(r"[^a-z0-9ñ]+", " ", (texto or "").lower().translate(str.maketrans("áéíóúü", "aeiouu"))).strip()


# 14-12-2026: se busca palabra por palabra. Antes «Ropa deportiva» buscaba «ropa d» y «Bebé y niños» «bebe y»: nunca
# coincidían con los pedidos («deportiva», «bebé/niños»).
_RELLENO = {"ropa", "para", "completa", "venta"}


def _raices(nombres):
    """«Polos» → «polo», «Casacas» → «casaca», «Bebé y niños» → «bebe» y «nino»: busca sin errores de plural."""
    salida = set()
    for n in nombres:
        for p in _plano(n).split():
            if len(p) >= 4 and p not in _RELLENO:
                salida.add(p[:max(4, min(len(p) - 1, 6))])
    return salida


def _coincide(texto, raices):
    if not raices:
        return True
    t = f" {_plano(texto)} "
    return any(f" {r}" in t for r in raices)


def perfil_de(usuario):
    """Su ficha: primero la activa del mismo tipo que su rol (quien tiene taller y ficha de maquinista ve lo de su rol)."""
    if not usuario.is_authenticated:
        return None
    fichas = list(usuario.perfiles.select_related("zona", "especialidad").order_by("pk"))
    return min(fichas, key=lambda p: (not p.activo, p.tipo != usuario.rol), default=None)


def _sub_zona(cerca, zona):
    nombre = zona.nombre if zona else "Lima"
    return f"{nombre} (tu zona)" if cerca == 2 else f"{nombre} (cerca de ti)" if cerca == 1 else nombre


def desde_para(usuario, marca=None):
    """Desde cuándo es «nuevo»: la última vez que abrió «Para ti» (o se le avisó), sin pasar de 7 días."""
    tope = timezone.now() - timedelta(days=DIAS_MAX)
    if marca is None:
        from .models import Novedad
        fila = Novedad.objects.filter(usuario=usuario).first()
        marca = fila.vistas_en if fila else None
    if marca is None:
        marca = usuario.creado if usuario.creado and usuario.creado > tope else tope
    return max(marca, tope)


def hace(momento):
    """«hace 5 min», «hace 3 h», «ayer», «hace 4 días»."""
    seg = max(0, int((timezone.now() - momento).total_seconds()))
    if seg < 3600:
        return f"hace {max(1, seg // 60)} min"
    if seg < 86400:
        return f"hace {seg // 3600} h"
    dias = seg // 86400
    return "ayer" if dias == 1 else f"hace {dias} días"


def _seccion(clave, titulo, icono, items, url_todos, texto_todos, vacio, nota="", con_filtro=True):
    for i in items[:MAX_ITEMS]:
        i["hace"] = hace(i["cuando"])
    for i in items:
        i.setdefault("nuevo", True)  # 14-12-2026: sin esto la página ponía «Reciente» a todas las chambas nuevas
    # La campanita (contar) solo suma items "nuevos"; los fallback (nuevo=False) se muestran pero no cuentan.
    # Tampoco los generales («se necesita personal»): se ven al final, pero no son de su oficio.
    n_nuevos = sum(1 for i in items if i.get("nuevo", True) and not i.get("general"))
    return {"clave": clave, "titulo": titulo, "icono": icono, "n": n_nuevos, "items": items[:MAX_ITEMS],
            "url_todos": url_todos, "texto_todos": texto_todos, "vacio": vacio, "nota": nota, "con_filtro": con_filtro}


def _acceso(usuario):
    from avisos import servicios
    try:
        return servicios.acceso_pedidos(usuario) if usuario else None
    except Exception:  # noqa: BLE001 - el cupo nunca tumba «Para ti»
        return None


def _nota_cupo(acceso, hay_gratis=False):
    """Council: el taller tiene que saber ANTES de tocar que escribirle a un cliente gasta su cupo semanal."""
    if acceso is None or (acceso.restantes is None and acceso.puede):
        return ""
    if acceso.motivo == "ficha":
        return "Completa tu ficha para poder escribirles."
    if acceso.restantes:
        return (f"{acceso.queda_txt} esta semana (WhatsApp gasta 1; Messenger o comentario, medio).{' Los marcados «Gratis» no gastan ninguno.' if hay_gratis else ''} Con el plan Ilimitado les escribes a todos.")
    if hay_gratis:
        return ("Ya usaste tus contactos de esta semana, pero a los marcados «Gratis» sí les puedes escribir. "
                "Con el plan Ilimitado les escribes a todos hoy.")
    return "Ya usaste tus contactos gratis de esta semana. Con el plan Ilimitado les escribes a todos hoy."


def _pedidos_clientes(desde, perfil, usuario=None, con_respaldo=True):
    from django.db.models import Count

    from avisos.models import PedidoContacto, PedidoVisto
    from avisos.servicios import HORAS_SIN_RESPUESTA

    from . import recomendar
    prendas = list(perfil.prendas.all()) if perfil else []
    raices = _raices([p.nombre for p in prendas] + [s.nombre for s in perfil.servicios.all()]) if perfil else set()
    mia = perfil.zona if perfil else None
    acceso = _acceso(usuario)
    con_cupo = acceso is not None and acceso.restantes is not None
    sin_respuesta = timezone.now() - timedelta(hours=HORAS_SIN_RESPUESTA)
    mios = set(PedidoContacto.objects.filter(usuario=usuario).values_list("pedido_id", flat=True)) if usuario else set()
    # council 14-12-2026: el que ya tiene sus 5 talleres no se recomienda ni suma en la campanita (salvo si ya le escribió)
    recientes = [p for p in PedidoVisto.contactables().annotate(n_contactos=Count("contactos")).order_by("-publicado")[:300]
                 if p.n_contactos < PedidoVisto.MAX_TALLERES or p.pk in mios][:200]
    # Percy 14-12-2026: con solo medio cliente de cupo no se recomiendan los de WhatsApp (gastan 1 y se rechazarían)
    if acceso is not None and acceso.medios is not None and acceso.medios < 2 and acceso.motivo != "cupo":
        recientes = [p for p in recientes if p.peso_cupo <= acceso.medios or p.pk in mios]

    def item(p, nuevo):
        cerca = recomendar.cercania(p.zona, mia)
        cant = f"{p.cantidad} prendas · " if p.cantidad else ""
        return {"titulo": f"Busca taller para {p.prendas}", "sub": f"{cant}{_sub_zona(cerca, p.zona)}", "cuando": p.publicado,
                "url": f"/avisos/pedido/{p.pk}/", "nuevo": nuevo,
                "puntos": recomendar.puntos(cerca, False, p.publicado) + (0.5 if p.cantidad else 0),
                # para la card (sitio/tarjetas.py)
                "obj": p, "cerca": cerca, "mio": p.pk in mios,
                "gratis": con_cupo and not p.n_contactos and p.publicado <= sin_respuesta}

    # 1. Pedidos nuevos de sus prendas
    suyos = [p for p in recientes if _coincide(p.prendas, raices)] if raices else []
    items = [item(p, True) for p in suyos if p.publicado > desde and p.pk not in mios]
    # 2. Respaldo para que la página no quede vacía: primero los de sus prendas que ya vio; si no hay, los recientes.
    respaldo = con_respaldo and not items
    de_lo_suyo = respaldo and bool(suyos)
    if respaldo:
        items = [item(p, False) for p in (suyos or recientes)[:15]]
    items = sorted(recomendar.ordenar(items), key=lambda i: i["mio"])  # a quien ya le escribió, al final

    de_que = ", ".join(p.nombre.lower() for p in prendas[:2])
    nota = ""
    if respaldo and items:
        if de_lo_suyo:
            nota = "No hay pedidos nuevos de lo que haces. Estos son los de los últimos días."
        elif raices:
            nota = "Ahora no hay pedidos de lo que haces. Te mostramos otros pedidos recientes de Lima."
        else:
            nota = "Todavía no sabemos qué prendas haces: estos son pedidos recientes de todo tipo."
    if items:  # council: el cupo se dice siempre, también junto a la nota de «no hay nuevos»
        nota = f"{nota} {_nota_cupo(acceso, any(i['gratis'] for i in items))}".strip()
    return _seccion("clientes", f"Clientes que buscan taller{' de ' + de_que if de_que else ''}", "ph-t-shirt", items,
                    "/avisos/?tipo=taller", "Ver todos los pedidos",
                    "Aún no hay pedidos que puedas atender. Te avisamos apenas llegue uno.",
                    nota=nota, con_filtro=bool(raices))


# council 14-12-2026: abrir la página marca todo como visto; sin esto, al volver de un aviso la lista salía vacía
NOTA_VISTO = "Ya viste lo nuevo. Esto es de los últimos días y sigue vigente."


def _o_lo_reciente(buscar, desde, con_respaldo=True):
    """(items, nota): lo nuevo o, si no hay, lo de los últimos días con nuevo=False (no suma en la campanita)."""
    items = buscar(desde)
    if items or not con_respaldo:
        return items, ""
    items = buscar(timezone.now() - timedelta(days=DIAS_MAX))
    for i in items:
        i["nuevo"] = False
    return items, NOTA_VISTO if items else ""


def chambas_para(oficios, desde, zona=None, raices=(), excluir_autor=None, generales=False):
    """Avisos «busco personal» de esos oficios, sin repetidos y con lo más útil primero. Lo usan «Para ti» y el resumen
    diario de «Alerta al toque» (avisos/alertas.py). Sin oficios devuelve todos.
    generales=True suma, más abajo, los que buscan gente sin decir el oficio («se necesita maquinistas»)."""
    from avisos.models import Aviso

    from . import recomendar
    qs = (Aviso.vigentes().filter(tipo=Aviso.Tipo.PERSONAL, creado__gt=desde).select_related("zona", "perfil__zona")
          .prefetch_related("perfil__busca_personal").order_by("-creado"))
    if excluir_autor:
        qs = qs.exclude(autor=excluir_autor)
    items, extra = [], recomendar.patrones_de(oficios)
    for a in recomendar.sin_repetidos(qs[:500]):
        general = False
        if oficios:
            de_aviso = recomendar.oficios_de_aviso(a, extra)
            general = generales and not de_aviso and recomendar.es_generico(a)
            if not (de_aviso & oficios or general):
                continue
        z = recomendar.zona_de(a)
        cerca = recomendar.cercania(z, zona)
        prenda = bool(raices) and _coincide(f"{a.titulo} {a.detalle}", raices)
        items.append({"titulo": a.titulo, "sub": f"{a.pago + ' · ' if a.pago else ''}{_sub_zona(cerca, z)}", "cuando": a.creado,
                      "url": f"/avisos/{a.pk}/", "general": general, "obj": a, "cerca": cerca,  # obj y cerca: para la card
                      "puntos": recomendar.puntos(cerca, prenda, a.creado) - (4 if general else 0)})
    return recomendar.ordenar(items)


def _chambas(desde, perfil, usuario=None, con_respaldo=True):
    from . import recomendar
    mis = recomendar.oficios_de_perfil(perfil)
    raices = _raices([p.nombre for p in perfil.prendas.all()]) if perfil else set()
    zona = perfil.zona if perfil else None
    items = chambas_para(mis, desde, zona, raices, usuario, generales=True)
    respaldo = con_respaldo and not items
    if respaldo:  # ya vio todo: antes la segunda visita salía vacía. No cuentan para la campanita.
        semana = timezone.now() - timedelta(days=DIAS_MAX)
        items = [{**i, "nuevo": False} for i in chambas_para(mis, semana, zona, raices, usuario, generales=True)[:15]]
    oficio = perfil.oficios_texto.lower() if perfil and perfil.oficios else ""
    nota = ""
    if items and not mis:
        nota = "Todavía no sabemos tu oficio: estas son chambas de todo tipo."
    elif items and respaldo:
        nota = "No hay chambas nuevas desde tu última visita. Estas son las de la semana."
    return _seccion("chambas", f"Talleres que buscan {oficio or 'personal'}", "ph-hand-waving", items,
                    "/avisos/?tipo=personal", "Ver todas las chambas",
                    "Aún no hay chambas nuevas de tu oficio. Te avisamos apenas salga una.", nota=nota, con_filtro=bool(mis))


def tiene_alerta(usuario):
    from avisos.alertas import alerta_vigente
    try:
        return bool(alerta_vigente(usuario))
    except Exception:  # noqa: BLE001
        return False


def _compradores(desde, con_respaldo=True):
    from avisos.models import Aviso
    items, nota = _o_lo_reciente(lambda d: [
             {"titulo": a.titulo, "sub": f"{'Hasta S/ ' + str(int(a.precio)) + ' · ' if a.precio else ''}{a.zona.nombre if a.zona_id else 'Lima'}",
              "cuando": a.creado, "url": f"/avisos/{a.pk}/", "obj": a}
             for a in Aviso.vigentes().filter(tipo=Aviso.Tipo.COMPRA, creado__gt=d).select_related("zona", "perfil__zona").order_by("-creado")[:60]], desde, con_respaldo)
    return _seccion("compradores", "Gente que busca comprar", "ph-shopping-bag", items, "/avisos/?tipo=compra",
                    "Ver todo lo que buscan", "Aún no hay compradores nuevos. Te avisamos apenas llegue uno.", nota=nota)


def _ofertas_taller(desde, con_respaldo=True):
    from avisos.models import Aviso
    from . import recomendar

    def buscar(d):
        avisos = recomendar.sin_repetidos(llave=lambda a: recomendar.plano(a.titulo), avisos=[
            a for a in Aviso.vigentes().filter(tipo=Aviso.Tipo.SERVICIO, creado__gt=d).select_related("zona", "perfil__zona")
            .order_by("-creado")[:150] if recomendar.es_servicio(a)])
        return [{"titulo": a.titulo, "sub": a.zona.nombre if a.zona_id else "Lima", "cuando": a.creado, "url": f"/avisos/{a.pk}/", "obj": a}
                for a in avisos[:60]]
    items, nota = _o_lo_reciente(buscar, desde, con_respaldo)
    return _seccion("ofertas", "Talleres y servicios que se ofrecen", "ph-storefront", items, "/talleres/",
                    "Ver todos los talleres", "Aún no hay ofertas nuevas. Mientras, compara los talleres.", nota=nota)


def mi_ficha_semana(perfil):
    """Visitas y toques al WhatsApp de su ficha en 7 días: el número que hace volver al dueño."""
    if not perfil or not perfil.activo:
        return None
    from django.db.models import Sum

    from directorio.models import Contacto, VistaDia
    hace = timezone.localdate() - timedelta(days=DIAS_MAX)
    vistas = VistaDia.objects.filter(perfil=perfil, fecha__gt=hace).aggregate(n=Sum("n"))["n"] or 0
    contactos = Contacto.objects.filter(perfil=perfil, creado__gt=timezone.now() - timedelta(days=DIAS_MAX)).count()
    return {"vistas": vistas, "contactos": contactos, "url": perfil.get_absolute_url()}


DIAS_RECORDATORIO = 7  # Percy 07-12-2026: «recordatorio a dueños… una vez por semana»


def toca_recordar(usuario):
    """¿Ya pasó una semana desde el último recordatorio de completar la ficha / verificarse?"""
    from .models import Novedad
    fila = Novedad.objects.filter(usuario=usuario).only("ficha_recordada").first()
    marca = fila.ficha_recordada if fila else None
    return marca is None or timezone.now() - marca >= timedelta(days=DIAS_RECORDATORIO)


def pendientes_confianza(usuario, perfil=None):
    """Lo que le falta para dar confianza: datos de su ficha o, si es cliente o marca, verificar su cuenta."""
    if perfil is None:
        perfil = perfil_de(usuario)
    if perfil is not None:
        if not perfil.activo:
            return []
        return [{"titulo": d["titulo"], "sub": d.get("para", ""), "cuando": timezone.now(), "url": d["url"]}
                for d in perfil.avance_ficha()["faltan"]]
    from directorio import verificacion as verif
    if usuario.rol in verif.ROLES_CUENTA and not verif.usuario_verificado(usuario):
        v = verif.de_usuario(usuario)
        if v and v.estado == "revision":
            return []
        return [{"titulo": "Verifica tu cuenta con tu DNI" + (" y tu RUC" if usuario.rol == "marca" else ""),
                 "sub": "Los talleres responden primero a quien está verificado", "cuando": timezone.now(),
                 "url": "/mi-ficha/verificar/"}]
    return []


def _confianza(usuario, perfil):
    items = pendientes_confianza(usuario, perfil)
    if not items:
        return None
    sec = _seccion("confianza", "Completa tu ficha" if perfil else "Verifica tu cuenta", "ph-shield-check", items,
                   "/mi-ficha/" if perfil else "/mi-ficha/verificar/",
                   "Ir a mi ficha" if perfil else "Verificar ahora", "", con_filtro=True)
    if not toca_recordar(usuario):
        sec["n"] = 0  # se ve en «Para ti», pero la campanita solo lo cuenta una vez por semana
    return sec


def secciones(usuario, desde=None, con_respaldo=True):
    """con_respaldo=False: solo lo nuevo (la campanita se calcula en cualquier página y no necesita lo ya visto)."""
    if not usuario.is_authenticated:
        return []
    desde = desde or desde_para(usuario)
    perfil = perfil_de(usuario)
    rol = usuario.rol
    if rol in ("taller", "proveedor"):
        salida = [_pedidos_clientes(desde, perfil, usuario, con_respaldo)]
    elif rol == "maquinista":
        salida = [_chambas(desde, perfil, usuario, con_respaldo)]
    elif rol in ("tienda", "particular"):
        salida = [_compradores(desde, con_respaldo)]
    else:
        salida = [_ofertas_taller(desde, con_respaldo)]
    try:
        conf = _confianza(usuario, perfil)
    except Exception:  # noqa: BLE001 - el recordatorio nunca rompe «Para ti»
        conf = None
    return salida + ([conf] if conf else [])


def contar(usuario, desde=None):
    """Total de novedades (para la campanita y para el aviso al celular)."""
    return sum(s["n"] for s in secciones(usuario, desde, con_respaldo=False))


def contar_cache(usuario):
    if not getattr(usuario, "is_authenticated", False) or usuario.is_staff:
        return 0
    from django.core.cache import cache
    llave = f"novedades:n:{usuario.pk}"
    n = cache.get(llave)
    if n is None:
        try:
            n = contar(usuario)
        except Exception:  # noqa: BLE001 - la campanita nunca rompe una página
            n = 0
        cache.set(llave, n, CACHE_SEG)
    return n


def marcar_vistas(usuario, momento=None, id_pedido=None):
    """momento = cuando se ARMÓ la página. id_pedido: si el usuario abrió uno específico, marca solo ese."""
    from django.core.cache import cache
    from .models import Novedad
    if id_pedido:
        from avisos.models import PedidoVisto
        # Percy: si entra a uno, marca solo ese como visto
        pedido = PedidoVisto.objects.filter(pk=id_pedido).first()
        if pedido:
            pedido.visto_por.add(usuario)
            return

    defaults = {"vistas_en": momento or timezone.now()}
    if toca_recordar(usuario) and pendientes_confianza(usuario):
        defaults["ficha_recordada"] = timezone.now()
    fila, _ = Novedad.objects.update_or_create(usuario=usuario, defaults=defaults)
    Novedad.objects.filter(pk=fila.pk).update(vistas=F("vistas") + 1)
    cache.delete(f"novedades:n:{usuario.pk}")


def beneficio_push(usuario):
    """«un cliente busque taller de polos»: lo que gana al activar avisos, dicho con lo suyo."""
    perfil = perfil_de(usuario)
    if usuario.rol in ("taller", "proveedor"):
        prendas = ", ".join(p.nombre.lower() for p in list(perfil.prendas.all())[:2]) if perfil else ""
        return f"un cliente busque taller{' de ' + prendas if prendas else ''}"
    if usuario.rol == "maquinista":
        oficio = perfil.oficios_texto.lower() if perfil and perfil.oficios else "tu oficio"
        return f"salga una chamba de {oficio}"
    if usuario.rol in ("tienda", "particular"):
        return "alguien busque comprar máquinas o insumos"
    return "haya talleres o servicios nuevos"


def texto_aviso(usuario, n, secs=None):
    """Título y cuerpo del aviso al celular: el primero nuevo con prenda y zona (es lo que se ve bloqueado)."""
    from .models import Configuracion
    nombre = Configuracion.actual().nombre_sitio
    secs = secs if secs is not None else secciones(usuario)
    primero = next((s["items"][0] for s in secs if s["items"]), None)
    otros = f" (y {n - 1} más)" if n > 1 else ""
    if primero:
        cuerpo = f"Nuevo: {primero['titulo']} · {primero['sub'].split(' · ')[-1]}{otros}."
    else:
        cuerpo = f"Tienes {n} novedad{'es' if n != 1 else ''}."
    if usuario.rol in ("taller", "proveedor") and secs and not secs[0].get("con_filtro"):
        cuerpo += " Dinos qué prendas haces y te avisamos solo de las tuyas."
    elif usuario.rol == "maquinista" and secs and not secs[0].get("con_filtro"):
        cuerpo += " Dinos tu oficio y te avisamos solo de lo tuyo."
    return {"title": nombre, "body": cuerpo, "url": "/para-ti/"}
