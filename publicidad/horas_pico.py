"""Horas pico de leads, para decidir a qué hora lanzar cada video de publicidad.

Percy (01-12-2026): «un botón en Telegram donde pueda ver las horas de mayor pico de
forma diaria, en qué momento sería bueno colocar las automatizaciones de envío según
la cantidad de leads que más se genera en esa franja horaria; también en Facebook».

Fuente: monitor-scraping/datos/avisos_genericos.jsonl. Se cuenta la hora en que la PERSONA publicó
(`fecha_publicacion`), solo cuando esa hora es confiable (council 01-12-2026):
- Facebook con segundos :00 = hora leída por OCR del texto «a las 3:10», sin a. m./p. m.
  (una publicación de la tarde queda como de madrugada): se descarta.
- fecha_publicacion casi igual a `capturado` = el buscador puso SU hora: se descarta.
- Duplicados (misma red, autor y texto): una sola vez.

Cada video tiene su público (clientes, maquinistas, talleres que buscan personal,
máquinas): su horario sale del pico de ESE público (28 días, 8-21 h), no del total,
que lo dominan los talleres que ofrecen servicio.
"""
from __future__ import annotations

import html
import json
import os
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LIMA = ZoneInfo("America/Lima")
AVISOS = Path(os.environ.get(
    "MONITOR_AVISOS", r"D:\proyectos\monitor-scraping\datos\avisos_genericos.jsonl"))

REDES = [("facebook", "Facebook"), ("whatsapp", "WhatsApp"), ("tiktok", "TikTok")]
REDES_LANZAMIENTO = [("facebook", "Facebook"), ("whatsapp", "WhatsApp")]  # TikTok aún sin publicador
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# (id de video, etiqueta, función que dice si un lead es de ese público)
VIDEOS = [
    ("clientes", "Clientes (buscan taller)", lambda l: l["tipo"] == "cliente"),
    ("maquinista", "Maquinistas (buscan chamba)", lambda l: l["tipo"] == "trabajador"),
    ("personal", "Talleres que buscan personal",
     lambda l: l["tipo"] == "taller" and l.get("contrata_personal") == "si"),
    ("maquinas", "Máquinas (compra y venta)", lambda l: l["tipo"] == "maquina"),
]

HORA_MIN, HORA_MAX = 8, 21  # se publica en grupos de 8 a 21
ANCHO_FRANJA = 2
MINIMO_RED = 30        # leads de una red para mostrar su actividad
MINIMO_VIDEO = 40      # leads de un público en una red para darle horario propio
MARGEN_CLARO = 1.2     # la 1.ª franja debe tener 20 % más que la 2.ª para llamarla «pico»
MINIMO_DIA = 25        # leads del mismo día de semana para la vista «Hoy»
ANTICIPO_MIN = 30      # lanzar media hora antes: el video ya está arriba cuando la gente entra


class SinDatos(Exception):
    """No se pudo leer avisos.jsonl."""


def _fecha(valor) -> datetime | None:
    if not valor:
        return None
    try:
        momento = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    if momento.tzinfo is None:  # WhatsApp guarda la hora local sin zona
        momento = momento.replace(tzinfo=LIMA)
    return momento.astimezone(LIMA)


def hora_confiable(fila: dict, publicado: datetime) -> bool:
    capturado = _fecha(fila.get("capturado"))
    if capturado is not None and abs((capturado - publicado).total_seconds()) < 60:
        return False  # el buscador copió su propia hora
    if fila.get("red") == "facebook" and publicado.second == 0:
        return False  # hora leída del texto sin a. m./p. m. (bug del buscador, 01-12-2026)
    return True


def cargar_leads(dias: int = 28, ahora: datetime | None = None, ruta: Path = AVISOS) -> list[dict]:
    """[{red, momento (Lima), tipo, contrata_personal}] confiables de los últimos `dias` días."""
    ahora = ahora or datetime.now(LIMA)
    desde = ahora - timedelta(days=dias)
    leads: list[dict] = []
    vistos: set[tuple] = set()
    try:
        archivo = ruta.open(encoding="utf-8")
    except OSError as exc:
        raise SinDatos(str(exc)) from exc
    with archivo:
        for linea in archivo:
            if not linea.strip():
                continue
            try:
                fila = json.loads(linea)
            except ValueError:
                continue  # línea a medio escribir por el buscador
            momento = _fecha(fila.get("fecha_publicacion"))
            if momento is None or not (desde <= momento <= ahora) or not hora_confiable(fila, momento):
                continue
            clave = (fila.get("red"), " ".join(str(fila.get("autor") or "").lower().split()),
                     " ".join(str(fila.get("texto") or "").lower().split())[:150])
            if clave in vistos:
                continue
            vistos.add(clave)
            leads.append({"red": fila.get("red") or "", "momento": momento, "tipo": fila.get("tipo") or "",
                          "contrata_personal": fila.get("contrata_personal") or ""})
    return leads


def conteo_por_hora(leads: list[dict]) -> Counter:
    return Counter(l["momento"].hour for l in leads if HORA_MIN <= l["momento"].hour <= HORA_MAX)


def mejores_franjas(conteo: Counter, n: int = 2, ancho: int = ANCHO_FRANJA) -> list[tuple[int, int]]:
    """Las `n` franjas de `ancho` horas con más leads dentro de 8-21, sin solaparse.
    [(hora_inicio, leads)]. Empate: la más temprana."""
    candidatas = []
    for inicio in range(HORA_MIN, HORA_MAX - ancho + 2):
        candidatas.append((inicio, sum(conteo.get(h, 0) for h in range(inicio, inicio + ancho))))
    candidatas.sort(key=lambda par: (-par[1], par[0]))
    elegidas: list[tuple[int, int]] = []
    for inicio, total in candidatas:
        if total <= 0 or len(elegidas) >= n:
            break
        if all(abs(inicio - otro) >= ancho for otro, _ in elegidas):
            elegidas.append((inicio, total))
    return elegidas


def pico_claro(franjas: list[tuple[int, int]]) -> bool:
    if not franjas:
        return False
    if len(franjas) == 1:
        return True
    return franjas[0][1] >= MARGEN_CLARO * franjas[1][1]


def hora_de_envio(inicio_pico: int) -> str:
    return (datetime(2000, 1, 1, inicio_pico) - timedelta(minutes=ANTICIPO_MIN)).strftime("%H:%M")


def horario_por_video(leads: list[dict]) -> list[dict]:
    """Para cada video y red: hora sugerida (o None si no hay pico claro / pocos datos)."""
    salida = []
    for video_id, etiqueta, es_del_publico in VIDEOS:
        por_red = {}
        for red, _ in REDES_LANZAMIENTO:
            del_publico = [l for l in leads if l["red"] == red and es_del_publico(l)]
            franjas = mejores_franjas(conteo_por_hora(del_publico))
            if len(del_publico) < MINIMO_VIDEO:
                por_red[red] = {"hora": None, "motivo": "pocos datos", "n": len(del_publico)}
            elif not pico_claro(franjas):
                por_red[red] = {"hora": None, "motivo": "sin pico claro", "n": len(del_publico)}
            else:
                por_red[red] = {"hora": hora_de_envio(franjas[0][0]), "inicio": franjas[0][0],
                                "motivo": "", "n": len(del_publico)}
        salida.append({"video": video_id, "etiqueta": etiqueta, "redes": por_red})
    return salida


def proximo_lanzamiento(horarios: list[dict], ahora: datetime) -> dict | None:
    """El próximo envío sugerido que todavía no pasó hoy; si no queda, el primero de mañana."""
    citas = []
    for h in horarios:
        for red, nombre in REDES_LANZAMIENTO:
            dato = h["redes"].get(red) or {}
            if dato.get("hora"):
                citas.append((dato["hora"], h["etiqueta"], nombre))
    if not citas:
        return None
    citas.sort()
    ahora_txt = ahora.strftime("%H:%M")
    for hora, etiqueta, red in citas:
        if hora > ahora_txt:
            return {"cuando": "hoy", "hora": hora, "video": etiqueta, "red": red}
    hora, etiqueta, red = citas[0]
    manana = DIAS[(ahora.weekday() + 1) % 7]
    return {"cuando": f"mañana {manana}", "hora": hora, "video": etiqueta, "red": red}


def actividad_por_red(leads: list[dict], ahora: datetime, vista: str) -> list[dict]:
    hace14 = ahora - timedelta(days=14)
    salida = []
    for red, nombre in REDES:
        de_red = [l for l in leads if l["red"] == red]
        mismo_dia = [l for l in de_red if l["momento"].weekday() == ahora.weekday()
                     and l["momento"].date() < ahora.date()]
        if vista == "hoy" and len(mismo_dia) >= MINIMO_DIA:
            semanas = len({l["momento"].date() for l in mismo_dia})
            base, fuente = mismo_dia, f"{semanas} últimos {DIAS[ahora.weekday()]}"
        else:
            base = [l for l in de_red if l["momento"] >= hace14]
            fuente = "últimos 14 días" if vista != "hoy" else f"pocos {DIAS[ahora.weekday()]}, uso 14 días"
        franjas = mejores_franjas(conteo_por_hora(base))
        salida.append({"red": red, "nombre": nombre, "total": len(base), "fuente": fuente,
                       "franjas": franjas, "claro": pico_claro(franjas),
                       "hoy": sum(1 for l in de_red if l["momento"].date() == ahora.date())})
    return salida


def analizar(leads: list[dict], ahora: datetime | None = None, vista: str = "hoy") -> dict:
    ahora = ahora or datetime.now(LIMA)
    horarios = horario_por_video(leads)
    return {"ahora": ahora, "vista": vista, "horarios": horarios,
            "proximo": proximo_lanzamiento(horarios, ahora),
            "redes": actividad_por_red(leads, ahora, vista)}


def _franja(inicio: int) -> str:
    return f"{inicio:02d}–{inicio + ANCHO_FRANJA:02d} h"


def texto_telegram(datos: dict) -> str:
    """Mensaje en HTML de Telegram: primero qué hacer, después el detalle."""
    e = html.escape
    ahora = datos["ahora"]
    lineas = [f"<b>⏰ Horas pico · {DIAS[ahora.weekday()]} {ahora:%d/%m}</b>"]
    p = datos["proximo"]
    if p:
        lineas.append(f"👉 <b>Próximo lanzamiento: {e(p['cuando'])} {p['hora']}</b> · "
                      f"video {e(p['video'].lower())} en {e(p['red'])}")
    else:
        lineas.append("👉 Todavía no hay un horario claro para ningún video: lanza a la hora que prefieras.")
    lineas += ["", "<b>📤 Hora de lanzamiento por video</b> (28 días)"]
    for h in datos["horarios"]:
        partes = []
        for red, nombre in REDES_LANZAMIENTO:
            dato = h["redes"][red]
            partes.append(f"{nombre} <b>{dato['hora']}</b>" if dato["hora"] else f"{nombre}: {dato['motivo']}")
        lineas.append(f"• {e(h['etiqueta'])}: " + " · ".join(partes))
    vista = "Hoy" if datos["vista"] == "hoy" else "14 días"
    lineas += ["", f"<b>📊 Cuándo hay más leads</b> (todos los públicos · {vista})"]
    for r in datos["redes"]:
        if r["total"] < MINIMO_RED:
            lineas.append(f"• {r['nombre']}: muy pocos leads ({r['total']}), sin hora pico todavía.")
            continue
        franjas = " y ".join(f"{_franja(i)} ({n} leads)" for i, n in r["franjas"])
        nota = "" if r["claro"] else " · casi parejo todo el día"
        lineas.append(f"• {r['nombre']} ({r['total']} leads, {e(r['fuente'])}): más a las {franjas}{nota}")
    hoy = " · ".join(f"{r['nombre']} {r['hoy']}" for r in datos["redes"])
    lineas += ["", f"Publicados hoy hasta las {ahora:%H:%M}: {hoy}",
               f"<i>Se lanza {ANTICIPO_MIN} min antes del pico para que el video ya esté arriba cuando "
               "la gente entra.</i>"]
    return "\n".join(lineas)


def reporte(vista: str = "hoy", ahora: datetime | None = None) -> str:
    ahora = ahora or datetime.now(LIMA)
    try:
        leads = cargar_leads(28, ahora)
    except SinDatos:
        return "⚠️ No encontré los leads del monitor (avisos_genericos.jsonl). Revisa que el disco D esté conectado."
    return texto_telegram(analizar(leads, ahora, vista))


if __name__ == "__main__":
    import re
    import sys
    print(re.sub(r"<[^>]+>", "", reporte(sys.argv[1] if len(sys.argv) > 1 else "hoy")))
