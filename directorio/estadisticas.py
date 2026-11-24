"""Estadísticas de la ficha para su dueño (embudo 24-11-2026, docs/PLAN_EMBUDO.md).
Gratis: el total de visitas y cuántos tocaron WhatsApp esta semana (eso engancha).
Con plan o en la prueba gratis: el detalle por día y por aviso. Nunca se muestra QUIÉN escribió (Ley 29733)."""
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Contacto, VistaDia

DIAS = 14


def resumen(perfil) -> dict:
    hoy = timezone.localdate()
    semana = timezone.now() - timedelta(days=7)
    return {
        "vistas": perfil.vistas,
        "vistas_semana": VistaDia.objects.filter(perfil=perfil, fecha__gt=hoy - timedelta(days=7)).aggregate(n=Sum("n"))["n"] or 0,
        "contactos_semana": Contacto.objects.filter(perfil=perfil, creado__gte=semana).count(),
    }


def detalle(perfil) -> dict:
    """Últimos 14 días: visitas y toques a WhatsApp por día; avisos con más mensajes en 30 días."""
    hoy = timezone.localdate()
    desde = hoy - timedelta(days=DIAS - 1)
    vistas = dict(VistaDia.objects.filter(perfil=perfil, fecha__gte=desde).values_list("fecha", "n"))
    toques = dict(Contacto.objects.filter(perfil=perfil, creado__date__gte=desde)
                  .annotate(dia=TruncDate("creado")).values("dia").annotate(n=Count("id")).values_list("dia", "n"))
    dias = [{"fecha": desde + timedelta(days=i), "vistas": vistas.get(desde + timedelta(days=i), 0),
             "toques": toques.get(desde + timedelta(days=i), 0)} for i in range(DIAS)]
    # dos gráficos separados (no doble eje): cada uno con su propia escala
    tope_v, tope_t = max([d["vistas"] for d in dias] + [1]), max([d["toques"] for d in dias] + [1])
    for d in dias:
        d["alto_v"], d["alto_t"] = round(100 * d["vistas"] / tope_v), round(100 * d["toques"] / tope_t)
    from avisos.models import Aviso
    por_aviso = list(Contacto.objects.filter(perfil=perfil, aviso_id__isnull=False, creado__gte=timezone.now() - timedelta(days=30))
                     .values("aviso_id").annotate(n=Count("id")).order_by("-n")[:5])
    titulos = dict(Aviso.objects.filter(pk__in=[a["aviso_id"] for a in por_aviso]).values_list("pk", "titulo"))
    return {"dias": dias, "total_vistas": sum(d["vistas"] for d in dias), "total_toques": sum(d["toques"] for d in dias),
            "por_aviso": [{"titulo": titulos.get(a["aviso_id"], "Aviso borrado"), "n": a["n"]} for a in por_aviso]}


def en_periodo(perfil, desde, hasta) -> dict:
    """Para el resumen al terminar la prueba gratis: cuánto le sirvió."""
    return {
        "vistas": VistaDia.objects.filter(perfil=perfil, fecha__gte=timezone.localdate(desde),
                                          fecha__lte=timezone.localdate(hasta)).aggregate(n=Sum("n"))["n"] or 0,
        "toques": Contacto.objects.filter(perfil=perfil, creado__gte=desde, creado__lte=hasta).count(),
    }
