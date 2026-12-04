"""Reporte de leads por hora para ChambaTex.

Percy (01-12-2026): «un reporte diario de leads en Telegram que diga qué hora
tiene más leads de los últimos 7 días, y proponer esa hora para lanzar la
publicidad». Este módulo tiene la lógica pura (sin base de datos) para poder
probarla; el bot le pasa las fechas ya consultadas.

Las fechas que llegan están en UTC (USE_TZ=True) y se convierten a hora de Lima
(TIME_ZONE = "America/Lima") para agrupar por hora del día.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

LIMA = ZoneInfo("America/Lima")

# Rango de horas en que la publicidad tiene sentido (la búsqueda de Hipertex va
# de 8:00 a 21:00). Fuera de esto no proponemos lanzar aunque salga otra hora.
HORA_MIN = 8
HORA_MAX = 21


def hora_local(momento: datetime) -> int:
    """Hora del día (0-23) en Lima para un `datetime` (con o sin zona)."""
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=ZoneInfo("UTC"))
    return momento.astimezone(LIMA).hour


def conteo_por_hora(momentos) -> Counter:
    """Cuenta leads por hora de Lima: Counter({9: 12, 18: 7, ...})."""
    return Counter(hora_local(m) for m in momentos if m is not None)


def mejor_hora(conteo: Counter) -> tuple[int | None, int]:
    """Hora (0-23) con más leads y cuántos. Empate: la más temprana."""
    if not conteo:
        return None, 0
    # sorted por (-cantidad, hora) => mayor cantidad y, a igual cantidad, la primera
    hora, cuantos = sorted(conteo.items(), key=lambda par: (-par[1], par[0]))[0]
    return hora, cuantos


def hora_para_lanzar(conteo: Counter) -> int | None:
    """La hora con más leads dentro del horario útil (8-21); si no hay, la global."""
    utiles = Counter({h: n for h, n in conteo.items() if HORA_MIN <= h <= HORA_MAX})
    hora, _ = mejor_hora(utiles)
    if hora is not None:
        return hora
    hora, _ = mejor_hora(conteo)
    return hora


def etiqueta_hora(hora: int) -> str:
    return f"{hora:02d}:00"


def leads_de_la_semana() -> list[datetime]:
    """Fechas de publicación de los leads de clientes de los últimos 7 días (UTC)."""
    from datetime import timedelta

    from django.utils import timezone

    from avisos.models import PedidoVisto

    desde = timezone.now() - timedelta(days=7)
    return list(
        PedidoVisto.objects.filter(publicado__gte=desde, oculto=False)
        .values_list("publicado", flat=True)
    )


def formatear_reporte(
    *,
    conteo: Counter,
    total_semana: int,
    total_hoy: int,
    red_mas_leads: str | None = None,
) -> str:
    """Texto listo para Telegram (sin HTML; el bot lo escapa)."""
    if total_semana == 0:
        return ("Sin leads en los últimos 7 días. "
                "Revisa que la carga de Hipertex esté corriendo (/actualizar).")

    lineas = ["Leads de los últimos 7 días", ""]
    hora, cuantos = mejor_hora(conteo)
    if hora is not None:
        lineas.append(f"Hora con más leads: {etiqueta_hora(hora)} ({cuantos} leads)")
        propuesta = hora_para_lanzar(conteo)
        if propuesta is not None:
            lineas.append(f"Propuesta de lanzamiento: {etiqueta_hora(propuesta)}")
        if HORA_MIN <= hora <= HORA_MAX:
            lineas.append("Está dentro del horario útil (8:00 a 21:00).")
        else:
            lineas.append(f"Ojo: fuera del horario útil ({HORA_MIN}:00 a {HORA_MAX}:00).")
    lineas.append(f"Total últimos 7 días: {total_semana}")
    lineas.append(f"Hoy: {total_hoy}")
    if red_mas_leads:
        lineas.append(f"Red con más leads: {red_mas_leads}")

    top = sorted(conteo.items(), key=lambda par: (-par[1], par[0]))[:5]
    if top:
        lineas.append("")
        lineas.append("Por hora:")
        for h, n in top:
            barra = "█" * min(n, 20)
            lineas.append(f"  {etiqueta_hora(h)}  {barra} {n}")
    return "\n".join(lineas)
