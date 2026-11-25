FONDOS = ("#E7EAF6", "#FBEBC8", "#DDF0E4", "#F8E0DA", "#E9E2F5", "#D9EEF4", "#F3E6D8")
PIEL = ("#F3CDA8", "#E2AE84", "#C98D60", "#A9714A", "#8A5638")
PELO = ("#1E1A1A", "#3B2A20", "#5A3B26", "#2B2B3A", "#7A4E2D", "#141414")
ROPA = ("#2E3D8F", "#0F7A53", "#A03526", "#6B4FA0", "#1F6F8B", "#C2621A", "#38404F")
GORRA = ("#2E3D8F", "#A03526", "#0F7A53", "#F0B34A")

PEINADOS = ("Corto", "Largo", "Moño", "Gorra", "Crespo", "Pañuelo")
SONRISAS = ("Amplia", "Media", "Suave")
LENTES = ("Sin lentes", "Redondos", "Cuadrados")
GENEROS = ("Neutro", "Mujer", "Hombre")


def opciones(nombres):
    return (("", "Al azar"),) + tuple((str(i), nombre) for i, nombre in enumerate(nombres))


PIELOPC = opciones(("Clara", "Clara morena", "Morena", "Morena oscura", "Oscura"))
PELOOPC = opciones(("Negro", "Café oscuro", "Café", "Azul obsidiana", "Castaño", "Negro azabache"))
PEINADOPC = opciones(PEINADOS)
ROPAOPC = opciones(("Azul", "Verde", "Rojo", "Morado", "Celeste", "Naranja", "Gris"))
FONDOOPC = opciones(("Lavanda", "Crema", "Menta", "Rosado", "Lila", "Cielo", "Arena"))
ACCESORIOOPC = opciones(("Azul", "Rojo", "Verde", "Mostaza"))
LENTESOPC = (("", "Al azar"), ("no", "Sin lentes"), ("redondos", "Redondos"), ("cuadrados", "Cuadrados"))
GENEROOPC = (("", "Al azar"),) + tuple((g.lower(), g) for g in GENEROS)
SONRISAOPC = opciones(SONRISAS)

MUESTRAS = {"av_piel": PIEL, "av_pelo": PELO, "av_ropa": ROPA, "av_fondo": FONDOS, "av_accesorio": GORRA}
CAMPOS = ("av_piel", "av_genero", "av_lentes", "av_pelo", "av_peinado", "av_accesorio", "av_ropa", "av_fondo", "av_sonrisa")


# -- Percy 25-11-2026: los NEGOCIOS (taller, servicio, tienda) llevan un local dibujado, no una persona --
# Se guardan en los mismos campos av_* (indices), con otro significado. Sin migracion:
#   av_ropa = color del toldo, av_sonrisa = forma del toldo, av_piel = color de la fachada,
#   av_accesorio = color del letrero, av_fondo = fondo
NEGOCIOS = ("taller", "proveedor", "tienda")
FACHADA = ("#F4EEE4", "#F2D8B5", "#D6E4EE", "#E9D9EA", "#D9E8D4")
FACHADA_NOMBRES = ("Blanco hueso", "Durazno", "Celeste", "Lila", "Verde agua")
TOLDOS = ("Rayas", "Liso", "Ondas")
MUESTRAS_NEGOCIO = {"av_piel": FACHADA, "av_ropa": ROPA, "av_fondo": FONDOS, "av_accesorio": GORRA}
GRUPOS_NEGOCIO = (
    ("av_ropa", "Color del toldo", ""),
    ("av_sonrisa", "Forma del toldo", ""),
    ("av_piel", "Color de la fachada", ""),
    ("av_accesorio", "Color del letrero", ""),
    ("av_fondo", "Fondo", ""),
)
# etiquetas propias del negocio (indice -> nombre); los demas grupos usan las de la persona
ETIQUETAS_NEGOCIO = {"av_piel": FACHADA_NOMBRES, "av_sonrisa": TOLDOS}
