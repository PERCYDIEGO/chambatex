"""Regla de Percy (04-11-2026): "todos los grupos tienen que ser de Perú, Lima".

fuera_de_lima(nombre) devuelve el motivo si el NOMBRE del grupo indica otro país u otra ciudad del Perú,
o "" si es de Lima o no dice lugar. Lo usan: publicar.py (no publica ahí), la unión automática (no se une),
buscar_grupos.py (no los guarda) y Central > Grupos (los marca).

Cuidado con los falsos positivos: "Villa El Salvador" es Lima (no el país), "usada" no es USA,
"Santiago de Surco" es Lima (no Santiago de Chile).
"""

from __future__ import annotations

import re

_LIMA = re.compile(
    r"\blima\b|sjl|s\.j\.l|san juan de lurigancho|mangomarca|z[aá]rate|campoy|gamarra|la victoria|\bate\b|vitarte|"
    r"santa anita|comas|carabayllo|puente piedra|los olivos|independencia|\bsmp\b|san mart[ií]n de porres|"
    r"villa el salvador|villa mar[ií]a|\bvmt\b|chorrillos|surco|san juan de miraflores|\bsjm\b|callao|"
    r"el agustino|r[ií]mac|bre[ñn]a|cercado|cono (norte|sur|este)|huachipa|chosica|lurigancho|santa clara|"
    r"salamanca|huayc[aá]n|jicamarca|santa rosa|canto grande|lince|jes[uú]s mar[ií]a|pueblo libre|miraflores|"
    r"san borja|san isidro|la molina|pachac[aá]mac|lur[ií]n|ventanilla|anc[oó]n|mi per[uú]",
    re.I,
)

_FUERA = [
    (r"colombia|bogot[aá]|medell[ií]n|\bcali\b|barranquilla", "Colombia"),
    (r"m[eé]xico|\bcdmx\b|guadalajara|monterrey", "México"),
    (r"argentin|buenos aires|c[oó]rdoba|villa celina|barrio celina|\bolimpo\b|la matanza|conurbano", "Argentina"),
    (r"venezuel|caracas", "Venezuela"),
    (r"ecuador|quito|guayaquil", "Ecuador"),
    (r"\bchile\b|santiago(?! de surco)", "Chile"),
    (r"bolivia|\bla paz\b|santa cruz de la sierra", "Bolivia"),
    (r"espa[ñn]a|madrid|barcelona", "España"),
    (r"\busa\b|estados unidos|miami|new york", "Estados Unidos"),
    (r"brasil|paraguay|uruguay|guatemala|honduras|nicaragua|costa rica|panam[aá]\b|rep[uú]blica dominicana|"
     r"(?<!villa )\bel salvador\b", "otro país"),
    (r"arequipa|trujillo|chiclayo|piura|cusco|cuzco|huancayo|juliaca|\bpuno\b|tacna|\bica\b|chimbote|"
     r"cajamarca|ayacucho|iquitos|pucallpa|tarapoto|huaraz|tumbes|moquegua|hu[aá]nuco|abancay|chincha|"
     r"ca[ñn]ete|huacho|barranca|sullana|talara|ja[eé]n|moyobamba", "otra ciudad del Perú"),
]


def fuera_de_lima(nombre: str) -> str:
    """Motivo si el grupo es de fuera de Lima; "" si es de Lima o el nombre no dice lugar."""
    n = str(nombre or "")
    if not n.strip():
        return ""
    for patron, lugar in _FUERA:
        m = re.search(patron, n, re.I)
        if m:
            # "Talleres Lima y Arequipa" sigue sirviendo: solo se excluye si NO menciona Lima
            if _LIMA.search(n):
                return ""
            return f"{lugar} ({m.group(0)})"
    return ""


def es_de_lima(nombre: str) -> bool:
    return not fuera_de_lima(nombre)


if __name__ == "__main__":
    pruebas = {
        "costureros villa el salvador": "", "Ropa usada en Perú": "", "TALLERES DE COSTURA": "",
        "Talleres de confecciones en santiago": "x", "SATÉLITES DE CONFECCIÓN EN BOGOTÁ.": "x",
        "COSTURERAS: BUSCO y/o DOY TRABAJO A TALLER DE COSTURA (Córdoba Argentina)": "x",
        "confeccionistas textiles Arequipa Peru": "x", "Costureros Lima y Arequipa": "",
        "COSTUREROS HUAYCAN": "", "Santiago de Surco emprendedores": "",
        "Grupo textil Talleres Fabricante Villa Celina": "x",
        "TALLERES DE COSTURA ,AVISOS Y VENTAS BARRIO CELINA ,OLIMPO Y TODO ZONA SUR": "x",
        "Este grupo ARGENTINO (incluye todas sus provincias)": "x",
    }
    for n, esperado in pruebas.items():
        r = fuera_de_lima(n)
        print("OK " if bool(r) == bool(esperado) else "MAL", repr(n), "->", r or "Lima / sin lugar")
