"""Lo que escribió el cliente en su pedido, listo para mostrarse en ChambaTex.

Percy 22-12-2026 («no lee la parte que dice BUSCO TALLER QUE HAGA ROPA DE BAÑO…», y dio el sí): el pedido muestra su
texto. Va sin comentarios ajenos ni restos de Facebook, y con celulares, correos, enlaces y nombres tapados (Ley
29733). Si queda dudoso se devuelve vacío: el pedido sale como antes, solo con sus datos y su foto.
"""
import re

from directorio.management.commands.importar_hipertex import OCULTO, plano, texto_anuncio

RE_INVISIBLE = re.compile("[\u034f\u200b-\u200f\u2060\ufeff\ufffc\ufe0f\u20e3]")  # «9️⃣8️⃣7️⃣» queda «987»
# Facebook pega tras el post un dominio al azar («qcnyVuos.com»), el nombre de la cuenta que lee y el post repetido.
RE_RESTOS = re.compile(
    r"(?<![@.\w/])(?=\w*[A-Z0-9])\w{4,14}\.com\b(?!/)|\bVer menos\b|\bEl contenido no está disponible\b"
    r"|\bSe desactivaron los comentarios\b|\bFotos de la publicación\b"
    r"|(?:\S+\s+){1,3}\d{1,2}\s?sem\b(?=\s+[A-ZÁÉÍÓÚÑ])")
RE_NO_ES_PEDIDO = re.compile(r"\bestuvo buscando recomendaciones\b", re.I)
RE_ES_PEDIDO = re.compile(r"taller|conf[ei]c+i?on|costur|servici|maquila|modista|destajer|fabricante|busc|ne[cs]es|"
                          r"solicit|requier|alguien|algun|\bhag[ao]|\bhacer", re.I)
RE_DIGITOS = re.compile(r"\+?(?:\d[\W_]{0,3}){6,}\d")  # «987*654_321»: lo que no agarra texto_anuncio
# shortcut: solo nombres de pila frecuentes; si se escapa uno raro, agregarlo aquí.
NOMBRES = set("""abel abigail adrian adriana alberto alejandra alejandro alex alexander alexandra alfredo alicia alonso
ana anais andrea andres angel angela angelica anthony antonia antonio ariana armando arturo beatriz benjamin bertha betty
blanca brayan brenda bryan camila carla carlos carmen carolina catalina cecilia celia cesar christian cinthia claudia
cristhian cristian cristina cynthia daniel daniela danny david delia diana diego dina doris duglas edgar edith eduardo
edwin elena eliana elias elizabeth elmer elsa elvis emilio enrique erick erika ernesto esteban esther eva evelyn fabiola
felipe felix fernanda fernando fiorella flor francisco franco franklin freddy fredy gabriel gabriela gerardo gianella
gilmer giovanna gisela gladys gloria gonzalo graciela guadalupe guillermo gustavo hector henry hilda hugo humberto ines
irene iris isabel ivan jackeline jaime janet javier jean jennifer jenny jessica jesus jhon jhonatan jimmy joaquin joel
john johnny jonathan jorge jose joselyn juan juana julia julian julio karen karina karla katherine kevin leonardo leonor
leslie leticia lidia liliana lizbeth lourdes lucia lucy luis luisa luz magaly manuel marco marcos margarita maria mariana
maribel mario marisol maritza marleny martha martin mauricio maximo mayra melissa mercedes miguel milagros miriam moises
monica nancy natalia nelly nestor nicolas nilda noemi norma olga omar oscar pablo paola patricia paul paula pedro percy
pilar rafael ramiro ramon raquel raul rebeca ricardo richard roberto rocio rodrigo roger rolando rosa rosario roxana
ruben ruth sandra santiago santos sara sebastian segundo sergio silvia sofia sonia stephanie susana teresa valeria
vanessa veronica vicente victor victoria vilma violeta walter wendy wilfredo william wilmer wilson ximena yanet yesenia
yolanda zoila""".split())
_MAYUS = r"[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñü]+"
RE_NOMBRE_Y_APELLIDO = re.compile(rf"\b({_MAYUS})\s+({_MAYUS})")
RE_CONTACTO_NOMBRE = re.compile(
    r"\b((?:preguntar|pregunten|comunicarse|hablar|coordinar|escribir|llamar|contactar|atte\.?|atentamente|soy|"
    r"contacto|sr|sra|srta|señor|señora|señorita)[\s.:,]+(?:(?:x|por|con|al?|la|el|sr|sra|srta|señor|señora|señorita)"
    r"[\s.:]+){0,3})([a-záéíóúñü]+)((?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+){0,2})", re.I)
# «San Juan de Lurigancho», «Villa María», «Hospital María Auxiliadora», «José Gálvez», «tela Santa Rosa»: son lugares
RE_ANTES_LUGAR = re.compile(r"\b(?:san|santa|santo|villa|hospital|av|avenida|jr|jiron|calle|mercado|galeria|estacion|"
                            r"urb|asoc|colegio|la|parque|cc|centro comercial)\.?\s*$")
_NO_APELLIDO = {"de", "del", "la", "el", "y", "en", "para", "con", "carlos", "gamarra", "lima", "sjl", "smp", "vmt"}


def _corte_por_nombre(t):
    """Dónde empieza «Carlos Acevedo Full cerrado…»: un comentario o una firma. Desde ahí no se publica."""
    for m in RE_NOMBRE_Y_APELLIDO.finditer(t):
        pila, apellido = plano(m.group(1)), plano(m.group(2))
        if pila in NOMBRES and apellido not in _NO_APELLIDO and not RE_ANTES_LUGAR.search(plano(t[:m.start()]) + " "):
            return m.start()
    return None


def _tapar_contacto(m):
    if plano(m.group(2)) not in NOMBRES:
        return m.group(0)
    return m.group(1) + "(nombre oculto)"


def texto_pedido(crudo, maximo=900):
    t = re.sub(r"\s+", " ", RE_INVISIBLE.sub("", str(crudo or ""))).strip()
    if RE_NO_ES_PEDIDO.search(t):
        return ""
    restos = RE_RESTOS.search(t)
    if restos:
        t = t[:restos.start()].strip()
    # el post pegado dos veces: se queda la primera
    otra = t.find(t[:25], 25) if len(t) > 50 else -1
    if otra > 0:
        t = t[:otra]
    t = RE_CONTACTO_NOMBRE.sub(_tapar_contacto, t)
    corte = _corte_por_nombre(t)
    if corte is not None:
        t = t[:corte]
    t = RE_DIGITOS.sub(OCULTO, texto_anuncio(t, maximo=maximo))
    t = re.sub(r"(?:\(oculto\)[\s,;/-]*){2,}", OCULTO + " ", t).strip()
    return t if RE_ES_PEDIDO.search(plano(t.replace(OCULTO, ""))) else ""
