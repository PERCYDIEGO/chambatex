"""Números de una ficha sin dueño para invitar a reclamarla (Percy 03-12-2026: de 4.183 fichas importadas solo 16
tienen dueño). Se muestran en la ficha («¿Es tu negocio?») y los usa el equipo para invitar por WhatsApp.
Solo se dicen números que ya pasaron (visitas, toques al WhatsApp, pedidos de su prenda): nada inventado y nada en 0.

Council 03-12-2026 (negocio, Ley 29733, UX): cada número con su periodo; los toques a su WhatsApp no se muestran al
público (solo a quien llega desde la invitación); la invitación PIDE PERMISO sin enlace, y si responde QUITAR la ficha
se oculta y su número no se vuelve a importar."""
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Count, Sum
from django.utils import timezone

DIAS = 30
DIAS_SIN_REPETIR = 30
CACHE_SEG = 3600
OCULTO_QUITAR = "quitar"


def _pedidos_normalizados():
    """Prendas de los pedidos de la semana, ya normalizadas, una vez por hora (no en cada ficha)."""
    from avisos.models import PedidoVisto
    from sitio.novedades import _plano

    def calcular():
        return [f" {_plano(t)} " for t in PedidoVisto.recientes().values_list("prendas", flat=True)[:1000]]
    return cache.get_or_set("gancho:pedidos", calcular, CACHE_SEG)


def _pedidos_de(perfil):
    """Clientes que buscaron taller esta semana para alguna de sus prendas (solo talleres)."""
    from sitio.novedades import _raices
    if perfil.tipo != "taller":
        return 0, ""
    prendas = [p.nombre for p in perfil.prendas.all()]
    raices = _raices(prendas)
    if not raices:
        return 0, ""
    n = sum(1 for t in _pedidos_normalizados() if any(f" {r}" in t for r in raices))
    return n, ", ".join(p.lower() for p in prendas[:2])


def numeros(perfil, dias=DIAS, cache=True):
    from django.core.cache import cache as cache_

    from .models import Contacto, VistaDia

    def calcular():
        hace = timezone.now() - timedelta(days=dias)
        vistas = VistaDia.objects.filter(perfil=perfil, fecha__gt=hace.date()).aggregate(n=Sum("n"))["n"] or 0
        contactos = Contacto.objects.filter(perfil=perfil, creado__gt=hace).count()
        pedidos, prendas = _pedidos_de(perfil)
        return {"vistas": vistas, "contactos": contactos, "pedidos": pedidos, "prendas": prendas, "dias": dias}
    n = cache_.get_or_set(f"gancho:{perfil.pk}:{dias}", calcular, CACHE_SEG) if cache else calcular()
    return {**n, "algo": bool(n["vistas"] or n["contactos"] or n["pedidos"])}


def frases(n, tu=False, con_toques=False):
    """[«En 30 días: 12 visitas a esta ficha», «Esta semana: 8 clientes buscaron taller de polos»].
    con_toques: suma cuántos tocaron su WhatsApp (solo para el dueño o el equipo, nunca para el público)."""
    su, ficha = ("tu", "tu ficha") if tu else ("su", "esta ficha")
    del30 = []
    if con_toques and n["contactos"]:
        del30.append(f"{n['contactos']} personas tocaron {su} WhatsApp" if n["contactos"] != 1 else f"1 persona tocó {su} WhatsApp")
    if n["vistas"]:
        del30.append(f"{n['vistas']} visita{'s' if n['vistas'] != 1 else ''} a {ficha}")
    salida = [f"En {n['dias']} días: {' y '.join(del30)}"] if del30 else []
    if n["pedidos"]:
        salida.append(f"Esta semana: {n['pedidos']} cliente{'s' if n['pedidos'] != 1 else ''} "
                      f"buscaron taller de {n['prendas']} en ChambaTex")
    return salida


def candidatos(limite=40):
    """Fichas importadas sin dueño, con WhatsApp en su anuncio y que no se invitaron hace poco, de más a menos interés."""
    from .models import Contacto, Perfil, VistaDia
    hace = timezone.now() - timedelta(days=DIAS)
    qs = (Perfil.objects.filter(origen=Perfil.Origen.IMPORTADO, dueno__isnull=True, activo=True)
          .exclude(whatsapp_anuncio="")
          .exclude(invitado_reclamo__gt=timezone.now() - timedelta(days=DIAS_SIN_REPETIR)))
    vistas = dict(VistaDia.objects.filter(perfil__in=qs, fecha__gt=hace.date()).values_list("perfil")
                  .annotate(n=Sum("n")).values_list("perfil", "n"))
    toques = dict(Contacto.objects.filter(perfil__in=qs, creado__gt=hace).values_list("perfil")
                  .annotate(n=Count("id")).values_list("perfil", "n"))
    ids = sorted(set(vistas) | set(toques), key=lambda i: toques.get(i, 0) * 3 + vistas.get(i, 0), reverse=True)[:limite]
    por_id = {p.pk: p for p in qs.filter(pk__in=ids).select_related("zona").prefetch_related("prendas", "rubros")}
    return [por_id[i] for i in ids if i in por_id]


def _de_que(perfil):
    if perfil.tipo == "maquinista":
        return f"maquinista{' de ' + perfil.oficios_texto.lower() if perfil.oficios else ''}"
    prendas = ", ".join(p.nombre.lower() for p in list(perfil.prendas.all())[:2])
    base = {"taller": "taller", "tienda": "tienda", "proveedor": "servicio"}.get(perfil.tipo, "negocio")
    return f"{base}{' de ' + prendas if prendas else ''}{' en ' + perfil.zona.nombre if perfil.zona_id else ''}"


def texto_invitacion(perfil):
    """1.er mensaje: sin enlace, pide permiso y ofrece salir. El enlace va solo si responde «sí» (texto_enlace)."""
    from sitio.models import Configuracion
    sitio = Configuracion.actual().nombre_sitio
    n = numeros(perfil, cache=False)
    gancho = ""
    if n["pedidos"]:
        gancho = f" Esta semana {n['pedidos']} cliente{'s' if n['pedidos'] != 1 else ''} buscaron taller de {n['prendas']} en la web."
    elif n["vistas"]:
        gancho = f" En el último mes {n['vistas']} persona{'s' if n['vistas'] != 1 else ''} la vieron."
    return (f"Hola, somos {sitio} (www.chambatex.pe), la web de talleres y maquinistas de Gamarra y Lima. "
            f"Vimos tu anuncio público de {_de_que(perfil)} y armamos una ficha con él, sin tu nombre ni tu número a la vista."
            f"{gancho} ¿Te paso el enlace para manejarla gratis? No te pedimos pagos ni códigos. "
            "Si no quieres aparecer ni que te escribamos, responde QUITAR: la quitamos y no te volvemos a escribir.")


def texto_enlace(perfil, url):
    """2.º mensaje, cuando respondió que sí."""
    return (f"¡Gracias! Este es el enlace de tu ficha: {url} Entra con el mismo celular de tu anuncio y pasa a tu nombre "
            "en un minuto. Ahí pones tus fotos, respondes a los clientes y sales primero en las búsquedas.")


def quitar(perfil):
    """Respondió QUITAR: se ocultan todas sus fichas sin dueño con ese número y el importador ya no las vuelve a crear."""
    from .models import Perfil
    qs = Perfil.objects.filter(dueno__isnull=True)
    qs = qs.filter(celular_huella=perfil.celular_huella) if perfil.celular_huella else qs.filter(pk=perfil.pk)
    return qs.update(activo=False, oculto_por=OCULTO_QUITAR, invitado_reclamo=timezone.now())


def pidio_quitar(huella):
    from .models import Perfil
    return bool(huella) and Perfil.objects.filter(celular_huella=huella, oculto_por=OCULTO_QUITAR).exists()
