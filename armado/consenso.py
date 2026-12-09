"""¿El precio de armado lo respaldan los usuarios? (Percy 09-12-2026)

- El voto de quien cose (taller, maquinista, servicio) se cuenta aparte del de quien manda a coser (marca, cliente):
  un cliente casi siempre dirá «alto» y un taller «bajo».
- Solo cuentan cuentas con celular verificado y votos de los últimos 90 días.
- Sello «Validado por talleres»: 5+ votos de quien cose y 60 % o más dice «justo».
- Si 60 % o más dice «bajo» o «alto», se SUGIERE mover el rango 10 % (lo aprueba el admin, nunca solo).
- Con 3+ precios propios («¿Cuánto cobras tú?») el rango sale de esos precios (cuartiles), ya no del estimado.
"""
from datetime import timedelta
from statistics import quantiles

from django.utils import timezone

from .models import ReaccionArmado

COSE = ("taller", "maquinista", "proveedor")
MANDA = ("marca", "cliente")
DIAS = 90
MIN_VOTOS = 5
MAYORIA = 0.6
MIN_PRECIOS = 3
RANGO = 0.15  # sin precios propios: estimado ± 15 % (cambia según tela, calidad y volumen)


def _vacio():
    return {"justo": 0, "bajo": 0, "alto": 0, "total": 0}


def consenso(prendas):
    """Devuelve {prenda_id: datos} para varias prendas en una sola consulta."""
    ids = [p.id for p in prendas]
    salida = {i: {"cose": _vacio(), "manda": _vacio(), "precios": []} for i in ids}
    filas = (ReaccionArmado.objects.filter(prenda_id__in=ids, usuario__celular_verificado=True,
                                           creado__gte=timezone.now() - timedelta(days=DIAS))
             .values_list("prenda_id", "tipo", "usuario__rol", "precio_propio"))
    for pid, tipo, rol, precio in filas:
        grupo = "cose" if rol in COSE else "manda" if rol in MANDA else None
        if not grupo:
            continue
        salida[pid][grupo][tipo] += 1
        salida[pid][grupo]["total"] += 1
        if grupo == "cose" and precio:
            salida[pid]["precios"].append(float(precio))
    for p in prendas:
        d = salida[p.id]
        c = d["cose"]
        d["sello"] = c["total"] >= MIN_VOTOS and c["justo"] / c["total"] >= MAYORIA
        d["sugerencia"] = None
        if c["total"] >= MIN_VOTOS:
            if c["bajo"] / c["total"] >= MAYORIA:
                d["sugerencia"] = "subir 10 %"
            elif c["alto"] / c["total"] >= MAYORIA:
                d["sugerencia"] = "bajar 10 %"
        precios = sorted(d["precios"])
        if len(precios) >= MIN_PRECIOS:
            q = quantiles(precios, n=4, method="inclusive")
            d["rango"] = (round(q[0], 2), round(q[2], 2))
            d["rango_fuente"] = f"precio de {len(precios)} talleres"
        else:
            base = float(getattr(p, "costo_total", 0) or 0)
            d["rango"] = (round(base * (1 - RANGO), 2), round(base * (1 + RANGO), 2))
            d["rango_fuente"] = "estimado"
    return salida


def texto_corto(d):
    """Lo que se ve en la tarjeta: «4 de 5 talleres: justo» o una invitación a votar."""
    c = d["cose"]
    if not c["total"]:
        return ""
    quien = "taller" if c["total"] == 1 else "talleres"
    return f"{c['justo']} de {c['total']} {quien}: justo"
