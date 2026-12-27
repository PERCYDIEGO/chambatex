"""Textos de los anuncios de Hipertex (personal y servicios).

Es el equivalente en Python de las plantillas que ya estaban en
`hipertex-anuncios/generador-anuncios.html`, mas las plantillas de servicios.

Idea clave: `texto_para_grupo()` devuelve una version distinta del mismo
anuncio para cada grupo. Publicar el mismo texto exacto en 15 grupos a la vez
es la forma mas rapida de que WhatsApp lo marque como spam.
"""

from __future__ import annotations

import zlib
from urllib.parse import quote

PERSONA = {
    "Recta": "rectista",
    "Remalle": "remalladora(o)",
    "Recubierta": "recubridora(o)",
    "Collareta": "collaretera(o)",
    "Cerradora": "operaria(o) de cerradora",
    "Botonera": "operaria(o) de botonera",
    "Ojaladora": "operaria(o) de ojaladora",
    "Atracadora": "operaria(o) de atracadora",
    "Pretinadora": "operaria(o) de pretinadora",
    "Cortador(a)": "cortador(a)",
    "Habilitado": "habilitador(a)",
    "Plancha": "planchador(a)",
    "Acabado / limpieza": "personal de acabado",
    "Ayudante": "ayudante de costura",
    "Ayudante de habilitación": "ayudante de habilitación",
    "Todista": "todista (que maneje todas las máquinas)",
}


def elegir(lista: list[str], semilla: int) -> str:
    return lista[semilla % len(lista)] if lista else ""


def lista_y(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " y " + items[-1]


def fmt_wa(numero: str) -> str:
    d = "".join(c for c in str(numero) if c.isdigit())
    if len(d) == 9:
        return f"{d[:3]} {d[3:6]} {d[6:]}"
    return d


def link_wa(numero: str, clave: str = "") -> str:
    d = "".join(c for c in str(numero) if c.isdigit())
    base = f"https://wa.me/51{d}"
    return base + (f"?text={quote(clave)}" if clave else "")


def _persona(op: str) -> str:
    return PERSONA.get(op, op.lower())


def _mayus(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def _semilla(grupo: str, campana: str) -> int:
    return zlib.crc32(f"{grupo}|{campana}".encode("utf-8"))


# --------------------------------------------------------------------- personal
# --------------------------------------------------------------------- muestristas
# Percy 17-11-2026: el muestrista NO trabaja en el taller ni tiene horario: hace la muestra en su casa
# o en su taller y se le paga por muestra. Campaña con datos["tipo"] = "muestra".
def _muestra_pago(d: dict) -> str:
    return _mayus(d.get("pagoj") or "pago por muestra")


def ad_muestra_largo(d: dict, s: int) -> str:
    ico = elegir(["🧵", "✂️", "🪡", "📐"], s)
    titulo = elegir(["SE BUSCA MUESTRISTA EXPERTO(A)", "TALLER BUSCA MUESTRISTA EXPERTO(A)",
                     "URGENTE: MUESTRISTA EXPERTO(A)"], s + 1)
    t = f"{ico} {titulo} {ico}\n\n"
    # Percy 17-11-2026: directo al grano, sin "Hipertex está en..." ni "muestristas para muestras"
    t += f"👗 {_mayus(d.get('prenda', 'todo tipo de prendas'))}\n"
    t += "🏠 En tu casa o en tu taller\n"
    t += "🕗 Sin horario, entregas en la fecha acordada\n"
    t += f"💰 {_muestra_pago(d)}\n\n"
    if d.get("extra"):
        t += f"{d['extra']}\n"
    clave = d.get("clave", "")
    t += f"\n📲 Escríbenos SOLO por WhatsApp: {fmt_wa(d.get('wa', ''))}\n"
    if clave:
        t += f"✍️ Envía la palabra {clave} para atenderte\n"
    t += f"👉 {link_wa(d.get('wa', ''), clave)}\n"
    t += "Envíanos tu nombre, fotos de tus muestras y tu experiencia."
    return t


def ad_muestra_corto(d: dict, s: int) -> str:
    clave = d.get("clave", "")
    return (
        f"{elegir(['🧵', '✂️', '📐'], s + 5)} Se busca muestrista experto(a) para {str(d.get('prenda') or 'todo tipo de prendas').rstrip('.')}.\n"
        f"En tu casa o tu taller, sin horario. {_muestra_pago(d)}.\n"
        f"📲 WhatsApp {fmt_wa(d.get('wa', ''))}" + (f" (escribe {clave})" if clave else "")
        + f" 👉 {link_wa(d.get('wa', ''), clave)}"
    )


def ad_muestra_mini(d: dict, s: int) -> str:
    clave = d.get("clave", "")
    return (
        f"{elegir(['Se necesita', 'Buscamos', 'Urgente'], s + 6)} muestrista experto(a) 🧵 en tu casa o taller, "
        f"sin horario. WhatsApp {fmt_wa(d.get('wa', ''))}" + (f", escribe {clave}" if clave else "")
    )


def ad_personal_largo(d: dict, s: int) -> str:
    if d.get("tipo") == "muestra":
        return ad_muestra_largo(d, s)
    ico = elegir(["🧵", "✂️", "🪡", "📢"], s)
    titulos = (
        ["SE NECESITA PERSONAL JORNALERO", "TALLER BUSCA PERSONAL", "URGENTE: PERSONAL DE CONFECCIÓN"]
        if d.get("tipo") == "jornalero"
        else ["SE BUSCA DESTAJERO(A)", "TRABAJO A DESTAJO", "SE NECESITA DESTAJERO(A) URGENTE"]
    )
    ops = d.get("ops", [])
    if len(ops) == 1 and d.get("tipo") == "jornalero":
        # Aviso de un solo puesto (Percy 07-11-2026): el título dice el puesto
        puesto = _persona(ops[0]).split(" (")[0].upper()
        titulos = [f"SE BUSCA {puesto}", f"TALLER BUSCA {puesto}", f"URGENTE: {puesto}"]
    titulo = elegir(titulos, s + 1)
    ciudad = str(d.get("lugar", "")).split(",")[0].upper()
    t = f"{ico} {titulo} – {ciudad} {ico}\n\n"
    t += f"{d.get('marca', 'Hipertex')} Confecciones busca:\n"
    for op in d.get("ops", []):
        # el titulo ya dice "a destajo": repetir "(operación de recta)" en cada linea sobraba
        t += f"✅ {_mayus(_persona(op))}\n"
    t += f"\n👗 Trabajamos {d.get('prenda', 'prendas')}"
    if d.get("tela"):
        t += f" en {d['tela']}"
    t += f"\n📍 {d.get('lugar', '')}\n"

    if d.get("tipo") == "jornalero":
        t += f"🕗 Lunes a viernes: {d.get('lv', '')}\n"
        t += f"🕗 Sábados: {d.get('s', '')}\n"
        jornal = f"Jornal S/ {d['jornal']} · " if d.get("jornal") else ""
        t += f"💰 {jornal}{_mayus(d.get('pagoj', 'pago semanal'))}\n"
    else:
        if d.get("cantidad"):
            t += f"📦 Lote de {d['cantidad']} prendas\n"
        if d.get("precio"):
            t += f"💰 S/ {d['precio']} por prenda\n"
        modal = d.get("modal", "taller")
        t += (
            "🏠 Trabajo en nuestro taller"
            if modal == "taller"
            else "🏠 Para llevar a tu taller (con máquina propia)"
            if modal == "casa"
            else "🏠 En nuestro taller o para llevar"
        )
        t += f"\n🚀 Inicio {d.get('inicio', 'inmediato')}\n"

    if d.get("apr"):
        t += "\n🌱 " + elegir(
            [
                "Si tienes ganas de superarte, este es tu lugar.",
                "Buscamos personas con ganas de aprender y superarse.",
                "Buscamos personas con ganas de superación y de aprender.",
            ],
            s + 2,
        ) + "\n"
        t += "📈 " + elegir(
            [
                "Te capacitamos en más operaciones y puedes subir de puesto.",
                "Aquí aprendes nuevas máquinas y creces dentro del taller.",
                "Línea de crecimiento: de ayudante a operario(a) y más.",
            ],
            s + 3,
        ) + "\n"
    if d.get("sinexp"):
        es_ayudante = any("ayudante" in op.lower() for op in d.get("ops", []))
        t += (
            "🙌 Para ayudante no necesitas experiencia, te enseñamos.\n"
            if es_ayudante
            else "🙌 No necesitas mucha experiencia, te enseñamos.\n"
        )

    t += "\n" + elegir(
        [
            "Trabajo estable, buen ambiente y pago puntual.",
            "Pago puntual y trabajo continuo.",
            "Buen ambiente, pago puntual y oportunidad de crecer.",
        ] + ([] if d.get("sinexp") else ["Buscamos gente responsable y con experiencia."]),
        s + 4,
    ) + "\n"
    if d.get("extra"):
        t += f"{d['extra']}\n"

    clave = d.get("clave", "")
    t += f"\n📲 Escríbenos SOLO por WhatsApp: {fmt_wa(d.get('wa', ''))}\n"
    if clave:
        t += f"✍️ Envía la palabra {clave} para atenderte\n"
    t += f"👉 {link_wa(d.get('wa', ''), clave)}\n"
    t += "Envíanos tu nombre, especialidad y experiencia."
    return t


def ad_personal_corto(d: dict, s: int) -> str:
    if d.get("tipo") == "muestra":
        return ad_muestra_corto(d, s)
    quien = lista_y([_persona(op) for op in d.get("ops", [])])
    clave = d.get("clave", "")
    wa = fmt_wa(d.get("wa", ""))
    enlace = link_wa(d.get("wa", ""), clave)
    ciudad = str(d.get("lugar", "")).split(",")[0]
    if d.get("tipo") == "jornalero":
        extra = ""
        if d.get("apr"):
            extra = "🌱 Con ganas de superación" + (", te enseñamos.\n" if d.get("sinexp") else ".\n")
        elif d.get("sinexp"):
            extra = "🙌 Te enseñamos.\n"
        jornal = f"Jornal S/ {d['jornal']}, " if d.get("jornal") else ""
        return (
            f"{elegir(['🧵', '✂️', '📢'], s + 5)} Se busca {quien} – {ciudad}, SJL.\n"
            f"Lunes a viernes {d.get('lv', '')} y sábados {d.get('s', '')}. {jornal}{d.get('pagoj', '')}.\n"
            f"{extra}"
            f"📲 WhatsApp {wa}" + (f" (escribe {clave})" if clave else "") + f" 👉 {enlace}"
        )
    cantidad = f" – {d['cantidad']} {d.get('prenda', '')}" if d.get("cantidad") else f" en {d.get('prenda', '')}"
    precio = f" a S/ {d['precio']} c/u" if d.get("precio") else ""
    modal = d.get("modal", "taller")
    donde = (
        "Para llevar (máquina propia)."
        if modal == "casa"
        else "En taller o para llevar."
        if modal == "ambos"
        else f"En taller, {ciudad}."
    )
    return (
        f"{elegir(['🧵', '✂️', '📢'], s + 5)} Destajo de {lista_y([op.lower() for op in d.get('ops', [])])}"
        f"{cantidad}{precio}.\n{donde} Inicio {d.get('inicio', 'inmediato')}.\n"
        f"📲 Solo WhatsApp {wa}" + (f" (escribe {clave})" if clave else "") + f" 👉 {enlace}"
    )


def ad_personal_mini(d: dict, s: int) -> str:
    if d.get("tipo") == "muestra":
        return ad_muestra_mini(d, s)
    if d.get("tipo") == "jornalero":
        q = lista_y([_persona(op) for op in d.get("ops", [])])
    else:
        q = "destajero(a) de " + lista_y([op.lower() for op in d.get("ops", [])])
    ciudad = str(d.get("lugar", "")).split(",")[0]
    clave = d.get("clave", "")
    return (
        f"{elegir(['Se necesita', 'Buscamos', 'Urgente'], s + 6)} {q}"
        f"{' con ganas de superación' if d.get('apr') else ''} 🧵 {ciudad}. "
        f"WhatsApp {fmt_wa(d.get('wa', ''))}" + (f", escribe {clave}" if clave else "")
    )


# --------------------------------------------------------------------- servicios
# Percy 08-11-2026: todo anuncio a clientes resalta el SERVICIO DE OJAL Y BOTÓN (el más rentable).
# Se apaga con datos["ojal_boton"] = False.
OJAL_BOTON_TITULO = ["🔘 SERVICIO DE OJAL Y BOTÓN 🔘", "🔘 TAMBIÉN HACEMOS OJAL Y BOTÓN 🔘", "🔘 OJAL Y BOTÓN PARA TALLERES Y MARCAS 🔘"]
OJAL_BOTON_DETALLE = "Ojales parejos y pegado de botones · pedidos grandes o pequeños · recogemos y entregamos (consulta tu zona)"


def _bloque_ojal(d: dict, s: int) -> str:
    if d.get("ojal_boton", True) is False:
        return ""
    return f"{elegir(OJAL_BOTON_TITULO, s + 5)}\n{OJAL_BOTON_DETALLE}\n\n"


def ad_servicios_largo(d: dict, s: int) -> str:
    marca = d.get("marca", "Hipertex")
    prendas = d.get("prendas", "polos, buzos, uniformes y casacas")
    servicios = d.get("servicios", "corte, confección, bordado y acabados")
    entrega = d.get("tiempo_entrega", "desde 7 días")
    zona = d.get("zona", "Mangomarca, San Juan de Lurigancho")
    clave = d.get("clave", "")
    wa = d.get("wa", "")

    t = elegir(
        [
            "✂️ TU MARCA, HECHA PRENDA POR PRENDA",
            "✂️ TU MARCA, HECHA PRENDA POR PRENDA",
            "🧵 TU MARCA, HECHA PRENDA POR PRENDA",
            f"✂️ {marca.upper()} | CONFECCIÓN A MEDIDA PARA TU MARCA",
        ],
        s,
    ) + "\n\n"
    t += _bloque_ojal(d, s)
    if d.get("destacado"):  # Percy 07-11-2026: los avisos a clientes siempre resaltan la costura de moda
        t += f"👗 {d['destacado']}\n\n"
    t += elegir(
        [
            "¿Buscas un taller que te entregue sin reclamos?",
            "¿Buscas un taller que te entregue sin reclamos?",
            "¿Tu proveedor de confección te está fallando?",
            "¿Quieres lanzar tu marca sin dolores de cabeza?",
        ],
        s + 1,
    ) + "\n"
    t += f"En {marca} {elegir(['fabricamos', 'confeccionamos', 'producimos'], s + 2)} {prendas}.\n\n"
    t += f"✅ {servicios.capitalize()}\n"
    t += f"⏱️ Entrega {entrega}\n"
    t += f"📍 {zona}\n"
    if d.get("recoge", True):
        t += "🚚 Recogemos tus prendas en tu taller\n"
    if d.get("diferencial"):
        t += f"⭐ {d['diferencial'].capitalize()}\n"
    if d.get("extra"):
        t += f"{d['extra']}\n"
    t += "\n" + elegir(
        [
            "Te cotizamos el mismo día, sin compromiso.",
            "Escríbenos y te pasamos el precio de tu pedido hoy.",
            "Sin intermediarios: hablas directo con el taller.",
            "Cotiza sin compromiso y recibe una propuesta el mismo día.",
        ],
        s + 3,
    ) + "\n"
    t += f"Atendemos de lunes a sábado de {d.get('horario', '8am a 7pm')}.\n\n"
    if clave:
        t += f"✍️ Escribe {clave} al WhatsApp: {fmt_wa(wa)}\n"
    else:
        t += f"✍️ Escríbenos al WhatsApp: {fmt_wa(wa)}\n"
    t += f"📲 {link_wa(wa, clave)}"
    return t


def ad_servicios_corto(d: dict, s: int) -> str:
    marca = d.get("marca", "Hipertex")
    prendas = d.get("prendas", "polos, buzos, uniformes y casacas")
    zona = d.get("zona", "Mangomarca, San Juan de Lurigancho")
    wa = d.get("wa", "")
    clave = d.get("clave", "")
    return (
        f"✂️ TU MARCA, HECHA PRENDA POR PRENDA\n"
        + ("🔘 SERVICIO DE OJAL Y BOTÓN · recogemos y entregamos\n" if d.get("ojal_boton", True) is not False else "")
        + (f"👗 {d['destacado']}\n" if d.get("destacado") else "")
        + f"En {marca} fabricamos {prendas}.\n"
        f"📍 {zona}\n"
        f"🚚 Recogemos tus prendas en tu taller\n"
        f"✍️ WhatsApp {fmt_wa(wa)}" + (f" (escribe {clave})" if clave else "") + f"\n"
        f"📲 {link_wa(wa, clave)}"
    )


# --------------------------------------------------------------------- servicio puntual (ojal y botón…)
def ad_servicio_puntual_largo(d: dict, s: int) -> str:
    """Un servicio suelto para talleres y marcas (Percy 07-11-2026: "uno netamente para hacer servicio de
    ojal y botón"). datos: servicio, incluye[], zona, entrega, recoge, destacado, clave, wa, horario, icono."""
    marca = d.get("marca", "Hipertex")
    servicio = d.get("servicio", "ojal y botón")
    zona = d.get("zona", "Mangomarca, San Juan de Lurigancho")
    wa, clave = d.get("wa", ""), d.get("clave", "")
    ico = d.get("icono", "🔘")
    t = elegir([f"{ico} SERVICIO DE {servicio.upper()} {ico}",
                f"{ico} ¿NECESITAS {servicio.upper()}? {ico}",
                f"{ico} {servicio.upper()} PARA TU TALLER O TU MARCA {ico}"], s) + "\n\n"
    if d.get("destacado"):
        t += f"👗 {d['destacado']}\n\n"
    t += elegir([f"¿Tu taller o tu marca necesita {servicio}?",
                 f"¿Tienes prendas listas y te falta el {servicio}?",
                 f"Terminamos tus prendas con {servicio}."], s + 1) + "\n"
    t += f"En {marca}{'' if 'confecc' in marca.lower() else ' Confecciones'} lo hacemos por ti.\n\n"
    for item in d.get("incluye") or [servicio.capitalize()]:
        t += f"✅ {item}\n"
    if d.get("entrega"):
        t += f"⏱️ Entrega {d['entrega']}\n"
    t += f"📍 {zona}\n"
    if d.get("recoge", True):
        t += "🚚 Recogemos y entregamos en tu taller\n"
    t += "\n" + elegir(["Te cotizamos el mismo día, sin compromiso.",
                        "Escríbenos con la cantidad y el modelo, y te pasamos el precio hoy.",
                        "Sin intermediarios: hablas directo con el taller."], s + 2) + "\n"
    if d.get("horario"):
        t += f"Atendemos de lunes a sábado de {d['horario']}.\n"
    t += f"\n✍️ {'Escribe ' + clave + ' al' if clave else 'Escríbenos al'} WhatsApp: {fmt_wa(wa)}\n"
    t += f"📲 {link_wa(wa, clave)}"
    return t


def ad_servicio_puntual_corto(d: dict, s: int) -> str:
    servicio = d.get("servicio", "ojal y botón")
    wa, clave = d.get("wa", ""), d.get("clave", "")
    return (
        f"{d.get('icono', '🔘')} Servicio de {servicio} para talleres y marcas.\n"
        + (f"👗 {d['destacado']}\n" if d.get("destacado") else "")
        + f"📍 {d.get('zona', 'Mangomarca, San Juan de Lurigancho')}"
        + (" · 🚚 Recogemos y entregamos\n" if d.get("recoge", True) else "\n")
        + f"✍️ WhatsApp {fmt_wa(wa)}" + (f" (escribe {clave})" if clave else "") + f"\n📲 {link_wa(wa, clave)}"
    )

# --------------------------------------------------------------------- interfaz
# --------------------------------------------------------------------- envios (destajo por operacion)
def ad_envio_destajo(d: dict, s: int) -> str:
    """Envios de anuncios (Hipertex Central): fotos del modelo + operaciones sueltas a destajo."""
    ico = elegir(["🧵", "✂️", "🪡", "📢"], s)
    titulo = elegir(["TRABAJO A DESTAJO", "SE BUSCA DESTAJERO(A)", "HAY OPERACIONES A DESTAJO"], s + 1)
    ciudad = str(d.get("lugar", "")).split(",")[0].upper()
    t = f"{ico} {titulo}" + (f" – {ciudad}" if ciudad else "") + f" {ico}\n\n"
    marca = d.get("marca", "Hipertex")
    t += f"{marca}{'' if 'confecc' in marca.lower() else ' Confecciones'} tiene trabajo para:\n"
    for op in d.get("ops", []):
        t += f"✅ {_mayus(str(op))}\n"
    if d.get("lugar"):
        t += f"\n📍 {d['lugar']}\n"
    t += elegir(["📷 Mira el modelo en las fotos.", "📷 En las fotos está el modelo.", "📷 Te dejo las fotos del modelo."], s + 2) + "\n"
    t += elegir(["Pago puntual y trabajo continuo.", "Trabajo estable y pago puntual.", "Buen ambiente y pago puntual."], s + 3) + "\n"
    clave = d.get("clave", "")
    if d.get("wa"):
        t += f"\n📲 Escríbenos por WhatsApp: {fmt_wa(d['wa'])}\n"
        if clave:
            t += f"✍️ Envía la palabra {clave} para atenderte\n"
        t += f"👉 {link_wa(d['wa'], clave)}\n"
    t += "Dinos qué operación haces y tu experiencia."
    return t


def ad_texto_libre(d: dict, s: int) -> str:
    mensajes = [str(m).strip() for m in (d.get("mensajes") or []) if str(m).strip()]
    if not mensajes and str(d.get("mensaje") or "").strip():
        mensajes = [str(d["mensaje"]).strip()]
    return elegir(mensajes or ["La chamba textil, al toque."], s)


VERSIONES = {
    "personal": {"largo": ad_personal_largo, "corto": ad_personal_corto, "mini": ad_personal_mini},
    "servicios": {"largo": ad_servicios_largo, "corto": ad_servicios_corto},
    "envios": {"largo": ad_envio_destajo, "corto": ad_envio_destajo},
    "servicio_puntual": {"largo": ad_servicio_puntual_largo, "corto": ad_servicio_puntual_corto},
    "texto_libre": {"largo": ad_texto_libre, "corto": ad_texto_libre, "mini": ad_texto_libre},
}


def texto_para_grupo(campana: dict, grupo: str) -> str:
    """Arma el texto del anuncio para un grupo concreto."""
    tipo = campana.get("tipo", "personal")
    version = campana.get("version", "largo")
    datos = dict(campana.get("datos", {}))
    datos.setdefault("marca", "Hipertex")
    for campo in ("wa", "clave", "lugar"):
        if not datos.get(campo):
            datos.pop(campo, None)

    # Una campaña de clientes (tipo "servicios") puede usar otra plantilla sin dejar de contar como clientes
    plantilla = datos.get("plantilla") if datos.get("plantilla") in VERSIONES else tipo
    generador = VERSIONES.get(plantilla, VERSIONES["personal"]).get(version, ad_personal_largo)
    s = _semilla(grupo, campana.get("id", ""))
    return generador(datos, s)
