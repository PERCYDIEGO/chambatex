"""Mini dibujo de la prenda para las tarjetas de /armado/ (Claude 09-12-2026, pedido de Percy).

Es el mismo dibujo del plano numerado de la ficha (templates/armado/tarifario.html, prendaSVG) pasado a Python, sin
números: así la tarjeta y la ficha se reconocen igual. Sale en el HTML (sin JavaScript). Espacio 300x330.
"""
import re

from django.utils.safestring import mark_safe

KY = 0.66  # las prendas de arriba se acortan en vertical desde el cuello (igual que en la ficha)


def _fy(y):
    return round(28 + (y - 28) * KY, 1)


def _acortar(svg):
    svg = re.sub(r'(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)', lambda m: f"{m.group(1)},{_fy(float(m.group(2)))}", svg)
    svg = re.sub(r' v(-?\d+(?:\.\d+)?)', lambda m: f" v{round(float(m.group(1)) * KY, 1)}", svg)
    return re.sub(r'cy="(-?\d+(?:\.\d+)?)"', lambda m: f'cy="{_fy(float(m.group(1)))}"', svg)


def _cuerpo(d):
    return f'<path class="m-body" d="{d}"/>'


def _costura(d):
    return f'<path class="m-seam" d="{d}"/>'


def mini_prenda(silueta, zonas):
    """SVG decorativo (aria-hidden) de la prenda según su silueta y las zonas de sus operaciones."""
    ids = set(z for z in zonas if z)
    tipo = silueta if silueta in ("superior", "pantalon", "short") else "superior"  # lista blanca: nunca se interpola
    if tipo == "short":
        if "bolsillo" in ids:                                    # bermuda: bolsillos y bragueta
            s = (_cuerpo("M90,25 L210,25 L218,170 L160,170 L150,120 L140,170 L82,170 Z") + _costura("M89,45 L211,45")
                 + _costura("M150,45 Q160,85 150,108") + _costura("M118,46 Q113,70 92,76") + _costura("M182,46 Q187,70 208,76")
                 + _costura("M83,157 L141,157 M159,157 L217,157"))
            caja = "45 10 210 175"
        else:                                                    # bóxer: pretina ancha, bolsa al frente, pierna corta
            s = (_cuerpo("M88,25 L212,25 L220,138 L162,146 L150,112 L138,146 L80,138 Z")
                 + _costura("M87,40 L213,40 M87,52 L213,52") + _costura("M150,56 Q176,82 152,108"))
            caja = "45 5 210 160"
        return _svg(caja, s)
    if tipo == "pantalon":
        jogger = "jareta" in ids or ("puno" in ids and "bragueta" not in ids)
        if jogger:                                               # bota angosta con puño, pretina elástica fruncida
            s = (_cuerpo("M90,25 L210,25 L204,320 L164,320 L150,130 L136,320 L96,320 Z")
                 + _costura("M89,38 L211,38 M89,50 L211,50") + _costura("M104,40 v8 M122,40 v8 M140,40 v8 M160,40 v8 M178,40 v8 M196,40 v8")
                 + _costura("M97,300 L137,300 M163,300 L203,300") + _costura("M118,56 Q112,80 94,90 M182,56 Q188,80 206,90"))
        else:
            s = (_cuerpo("M90,25 L210,25 L222,320 L162,320 L150,130 L138,320 L78,320 Z") + _costura("M89,45 L211,45")
                 + _costura("M150,45 Q160,85 150,108") + _costura("M79,305 L137,305 M163,305 L221,305"))
            if "bolsillo-welt" in ids:                           # vestir y chino: bolsillo al sesgo
                s += _costura("M120,46 L98,96 M180,46 L202,96")
            else:                                                # jean: bolsillo en «J»
                s += _costura("M118,46 Q113,70 92,76 M182,46 Q187,70 208,76")
            if "bolsillo-monedero" in ids and "bolsillo-welt" not in ids:
                s += _costura("M184,52 h14 v14 h-14")            # bolsillo relojero del jean
            if "pinzas" in ids and "bolsillo-monedero" not in ids:  # vestir: raya planchada al centro de cada pierna
                s += '<path class="m-raya" d="M116,60 L108,318 M184,60 L192,318"/>'
        return _svg("30 10 240 325", s)
    manga = ("larga" if ids & {"manga-larga", "puno", "tapeta-manga"}
             else "corta" if ids & {"manga-corta", "basta-manga"} else "sin")
    lados = {"larga": (" L215,42 L250,70 L285,235 L255,245 L214,118", " L86,118 L45,245 L15,235 L50,70 L85,42 Z"),
             "corta": (" L215,42 L265,95 L235,125 L212,108", " L88,108 L65,125 L35,95 L85,42 Z"),
             "sin": (" L200,34 L212,108", " L88,108 L100,34 Z")}[manga]
    s = ""
    if "capucha" in ids:
        s += _cuerpo("M108,40 Q102,-6 150,4 Q198,-6 192,40 Q150,22 108,40 Z")
    s += _cuerpo("M125,28 Q150,52 175,28" + lados[0] + " L212,315 L88,315" + lados[1])
    s += _costura({"larga": "M215,42 L214,118 M85,42 L86,118", "corta": "M215,42 L212,108 M85,42 L88,108",
                   "sin": "M0,0"}[manga])
    s += _costura("M89,303 L211,303")
    if manga == "larga" and "puno" in ids:
        s += _costura("M281,222 L251,232 M19,222 L49,232")
    if ids & {"rib-cuello", "cuello-redondo"}:
        s += _costura("M128,30 Q150,48 172,30")
    camisa = "canesu" in ids                                     # camisa: canesú; el polo piqué no lo tiene
    if "cuello-camisero" in ids:
        s += _cuerpo("M125,28 L131,60 L150,40 L169,60 L175,28 Q150,42 125,28 Z" if camisa
                     else "M125,28 L136,50 L150,40 L164,50 L175,28 Q150,42 125,28 Z")
    if "tapeta-pecho" in ids:
        if camisa:                                               # tapeta entera con botones
            s += _costura("M150,52 L150,312")
            s += "".join(f'<circle class="m-btn" cx="150" cy="{y}" r="4.5"/>' for y in (80, 140, 200, 260))
        else:                                                    # piqué: tapeta corta, 2 botones, aberturas al costado
            s += _costura("M150,52 L150,124")
            s += "".join(f'<circle class="m-btn" cx="150" cy="{y}" r="4.5"/>' for y in (74, 106))
            s += _costura("M93,288 L93,314 M207,288 L207,314")
    if "bolsillo" in ids:
        s += _costura("M172,128 h26 v32 h-26 Z")
    if "bolsillo-canguro" in ids:
        s += _costura("M112,222 L188,222 L198,272 L102,272 Z")
    s = _acortar(s)
    x0 = 10 if manga == "larga" else 30 if manga == "corta" else 80
    y0 = -6 if "capucha" in ids else 18
    return _svg(f"{x0} {y0} {300 - 2 * x0} {_fy(318) + 6 - y0}", s)


def _svg(caja, cuerpo):
    # mark_safe: solo literales y números calculados aquí; nunca interpolar silueta ni zonas (vienen del admin)
    return mark_safe(f'<svg class="arm-mini" viewBox="{caja}" aria-hidden="true" focusable="false">{cuerpo}</svg>')
