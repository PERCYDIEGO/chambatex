"""
Datos reales del mercado textil peruano (Gamarra/Lima).
Precios referenciales en S/ por operación (sin margen).
Fuente: cotizador interno + encuesta a talleres de Lima 2024-2025.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from directorio.models import Prenda, Servicio, TipoMaquina
from armado.models import PrendaArmado, OperacionArmado, CostoOperacion, RecetaPrenda, RecetaOperacion


PRENDAS_BASE = [
    # (nombre_catalogo_chambatex, codigo, icono_phosphor, orden, descripcion)
    ("Polos", "polo-basico", "t-shirt", 1, "Polo cuello redondo manga corta, algodón jersey"),
    ("Polo (con tapeta)", "polo-polo", "shirt-folded", 2, "Polo tipo polo (cuello con tapeta y botones)"),
    ("Casacas", "casaca-bomber", "jacket", 3, "Casaca bomber con cierre, bolsillos, puños y pretina elástica"),
    ("Pantalones", "pantalon-jogger", "pants", 4, "Pantalón jogger con elástico, bolsillos, pretina"),
    ("Jeans", "jean-clasico", "pants", 5, "Jean 5 bolsillos, bragueta, remaches, presillas"),
    ("Camisas", "camisa-casual", "shirt-folded", 6, "Camisa manga larga, cuello camisero, tapeta, puños, canesú"),
    ("Blusas", "blusa-manga-corta", "shirt-folded", 7, "Blusa manga corta, cuello redondo, pinzas, basta"),
    ("Vestidos", "vestido-casual", "dress", 8, "Vestido manga corta, cuello redondo, cierre invisible, forro"),
    ("Poleras y hoodies", "polera-hoodie", "hoodie", 9, "Buzo con capucha, bolsillo canguro, puños y pretina elástica"),
    ("Buzos", "buzo-cuello-redondo", "hoodie", 10, "Buzo cuello redondo, manga larga, puños y pretina elástica"),
    ("Shorts", "short-bermuda", "pants", 11, "Short/bermuda con bolsillos, bragueta o elástico, presillas"),
    ("Ropa deportiva", "leggings-deportivo", "pants", 12, "Leggings lycra, pretina elástica, entrepierna, basta"),
    ("Bebé y niños", "conjunto-bebe", "t-shirt", 13, "Conjunto bebé: body + pantalón, broches, elásticos"),
    ("Uniformes", "uniforme-polo", "coat-hanger", 14, "Polo uniforme con bordado logo, bolsillo, presillas"),
    ("Chompas y tejido", "chompa-punto", "t-shirt", 15, "Chompa tejida punto, cuello, mangas, basta"),
    ("Gorras y accesorios", "gorra-bordada", "cap", 16, "Gorra estructurada, bordado frontal, cierre ajustable"),
    ("Lencería", "conjunto-lenceria", "dress", 17, "Conjunto lencería: elásticos, ribetes, forro, broches"),
]


OPERACIONES_BASE = [
    # (codigo, nombre, grupo, icono, orden_global, precio_ref, veces_default, unidad, maquina_slug, servicio_slug)
    # PREPARACIÓN
    ("patronaje", "Patronaje y desarrollo de moldes", "preparacion", "pencil-ruler", 1, 15.00, 1, "prenda", None, "patronaje-y-moldes"),
    ("corte-tela", "Corte de tela (extendido y marcado)", "corte", "scissors", 2, 8.00, 1, "prenda", "cortadora", "corte"),
    ("corte-forro", "Corte de forro y entretela", "corte", "scissors", 3, 3.00, 1, "prenda", "cortadora", "corte"),
    ("habilitado", "Habilitado / picado de piezas", "preparacion", "stack", 4, 2.50, 1, "prenda", None, "confeccion-completa-maquila"),
    ("marcado", "Marcado de piezas (tizas, talco)", "preparacion", "pencil", 5, 0.50, 1, "prenda", None, "confeccion-completa-maquila"),

    # COSTURA BÁSICA
    ("recta", "Costura recta (unión piezas principales)", "costura", "needle", 10, 3.00, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("remalle", "Remallado / overlock (orillos)", "costura", "spiral", 11, 1.50, 1, "prenda", "remalladora", "remalle-y-recubierto"),
    ("recubierto", "Recubierto (collareta, dobladillos)", "costura", "wave-sine", 12, 2.00, 1, "prenda", "recubridora", "remalle-y-recubierto"),
    ("orillado", "Orillado (puntada decorativa borde)", "costura", "line-segments", 13, 1.20, 1, "prenda", "orilladora", "remalle-y-recubierto"),

    # ARMADO / ENSAMBLAJE
    ("hombreado", "Hombreado (unir delantero-espalda)", "armado", "needle", 20, 0.80, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("cerrado-cuerpo", "Cerrado de cuerpo (costados)", "armado", "spiral", 21, 1.20, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("cerrado-manga", "Cerrado de manga", "armado", "spiral", 22, 1.00, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("union-piernas", "Unión de piernas (pantalones)", "armado", "spiral", 23, 1.50, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("entrepierna", "Entrepierna / tiro", "armado", "spiral", 24, 1.20, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("union-paneles", "Unión de paneles / piezas", "armado", "square", 25, 0.80, 1, "prenda", "recta", "confeccion-completa-maquila"),

    # MANGAS
    ("manga-larga", "Pegado manga larga", "mangas", "t-shirt", 30, 1.50, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("manga-corta", "Pegado manga corta", "mangas", "t-shirt", 31, 1.00, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("manga-ranglan", "Pegado manga ranglan", "mangas", "t-shirt", 32, 2.00, 2, "prenda", "recta", "confeccion-completa-maquila"),
    ("puno", "Pegado puño de manga", "mangas", "t-shirt", 33, 1.20, 2, "par", "recta", "confeccion-completa-maquila"),
    ("tapeta-manga", "Tapeta / placket de manga", "mangas", "line-vertical", 34, 1.50, 2, "par", "recta", "confeccion-completa-maquila"),
    ("despunte-puno", "Despunte puño", "mangas", "ruler", 35, 0.50, 2, "par", "recta", "confeccion-completa-maquila"),
    ("basta-manga", "Basta de manga", "mangas", "ruler", 36, 0.40, 2, "par", "recubridora", "planchado-y-acabado"),
    ("despunte-cisa", "Despunte de cisa/sisa", "mangas", "ruler", 37, 0.30, 2, "par", "recta", "planchado-y-acabado"),

    # CUELLO Y TAPETAS
    ("cuello-redondo", "Pegado cuello redondo", "cuello", "t-shirt", 40, 1.00, 1, "prenda", "recubridora", "confeccion-completa-maquila"),
    ("cuello-camisero", "Pegado cuello camisero (con pie)", "cuello", "shirt-folded", 41, 2.50, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("cuello-alto", "Pegado cuello alto / tortuga", "cuello", "t-shirt", 42, 1.80, 1, "prenda", "recubridora", "confeccion-completa-maquila"),
    ("tapeta-hombro", "Tapeta de hombro y cuello", "cuello", "line-vertical", 43, 3.00, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("pegado-tapeta", "Pegado tapeta delantera", "cuello", "line-vertical", 44, 1.20, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("vivo-cuello", "Vivo / ribete de cuello", "cuello", "line-segments", 45, 0.80, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("despunte-cuello", "Despunte de cuello", "cuello", "ruler", 46, 0.50, 1, "prenda", "recta", "planchado-y-acabado"),
    ("cuello-pie", "Pie de cuello (collar stand)", "cuello", "ruler", 47, 0.60, 1, "prenda", "recta", "confeccion-completa-maquila"),

    # BOLSILLOS
    ("bolsillo", "Bolsillo tipo parche (pecho/trasero)", "cierres", "square", 50, 1.50, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("bolsillo-welt", "Bolsillo welt / de ribete", "cierres", "square", 51, 3.00, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("bolsillo-canguro", "Bolsillo canguro (buzos)", "cierres", "square", 52, 2.00, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("bolsillo-parche", "Bolsillo parche (pantalones)", "cierres", "square", 53, 1.20, 2, "par", "recta", "confeccion-completa-maquila"),
    ("bolsillo-monedero", "Bolsillo monedero (jeans)", "cierres", "square", 54, 1.00, 1, "unidad", "recta", "confeccion-completa-maquila"),

    # CIERRES Y REMATES
    ("pretina", "Pegado pretina / cinturilla", "cierres", "ruler", 60, 2.00, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("cierre", "Pegado cierre / cremallera", "cierres", "arrows-vertical", 61, 2.50, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("cierre-invisible", "Cierre invisible", "cierres", "arrows-vertical", 62, 3.00, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("bragueta", "Bragueta (jeans/pantalones)", "cierres", "arrows-vertical", 63, 3.50, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("ojales", "Ojales (por unidad)", "cierres", "circles-three", 64, 0.30, 1, "unidad", "ojaladora", "ojal-y-boton"),
    ("botones", "Botones (cosido por unidad)", "cierres", "circles-three", 65, 0.15, 1, "unidad", "botonadora", "ojal-y-boton"),
    ("ojal-boton", "Ojal y botón completo (servicio)", "cierres", "circles-four", 66, 1.50, 1, "prenda", "ojaladora", "ojal-y-boton"),
    ("remaches", "Remaches (jeans)", "cierres", "circles-three", 67, 0.20, 1, "unidad", "remachadora", "confeccion-completa-maquila"),
    ("ojetes", "Ojetes", "cierres", "circles-three", 68, 0.25, 1, "unidad", "ojetera", "confeccion-completa-maquila"),
    ("presillas", "Presillas / trabillas", "cierres", "line-vertical", 69, 0.40, 5, "unidad", "recta", "confeccion-completa-maquila"),
    ("jareta", "Jareta / cordón elástico", "cierres", "arrows-horizontal", 70, 0.80, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("elastico", "Pegado elástico (pretina/mangas)", "cierres", "arrows-horizontal", 71, 1.00, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("canesu", "Canesú / yoke", "armado", "line-vertical", 72, 1.50, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("tapeta-pecho", "Tapeta de pecho (camisas)", "cierres", "line-vertical", 73, 2.00, 1, "prenda", "recta", "confeccion-completa-maquila"),

    # DETALLES DE COSTURA
    ("pinzas", "Pinzas / dardos", "costura", "needle", 80, 0.60, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("pliegues", "Pliegues / tablas", "costura", "arrows-vertical", 81, 0.80, 1, "unidad", "recta", "confeccion-completa-maquila"),
    ("ribete", "Ribete / vivo / binding", "acabados", "line-segments", 82, 0.50, 1, "metro", "recta", "confeccion-completa-maquila"),
    ("abertura-lateral", "Abertura lateral / side split", "acabados", "line-vertical", 83, 0.60, 2, "unidad", "recta", "confeccion-completa-maquila"),
    ("media-luna", "Media luna (refuerzo sisa)", "armado", "line-segments", 84, 0.30, 1, "unidad", "recta", "confeccion-completa-maquila"),

    # CAPUCHA Y FORRO
    ("capucha", "Capucha (armado y pegado)", "armado", "t-shirt", 90, 3.00, 1, "prenda", "recta", "confeccion-completa-maquila"),
    ("forro", "Forro (unión y basta)", "armado", "line-segments", 91, 2.50, 1, "prenda", "recta", "confeccion-completa-maquila"),

    # ACABADOS FINALES
    ("basta", "Basta / dobladillo / ruedo", "acabados", "ruler", 100, 1.00, 1, "prenda", "recubridora", "planchado-y-acabado"),
    ("cinta-basta", "Cinta de basta / hem tape", "acabados", "ruler", 101, 0.50, 1, "metro", None, "planchado-y-acabado"),
    ("despunte-hombro", "Despunte de hombro", "acabados", "ruler", 102, 0.30, 2, "unidad", "recta", "planchado-y-acabado"),
    ("limpieza-hilos", "Limpieza / corte de hilos", "acabados", "wind", 103, 0.40, 1, "prenda", None, "planchado-y-acabado"),
    ("planchado", "Planchado final por prenda", "acabados", "iron", 104, 1.50, 1, "prenda", "plancha", "planchado-y-acabado"),

    # CONTROL Y EMPAQUE
    ("control-calidad", "Control de calidad (revisión 4 puntos)", "control", "seal-check", 110, 1.00, 1, "prenda", None, "control-de-calidad"),
    ("etiquetado", "Etiquetado (marca, talla, composición)", "empaque", "tag", 111, 0.30, 1, "prenda", None, "etiquetas"),
    ("empaque", "Empaque / embolsado / doblado", "empaque", "package", 112, 0.50, 1, "prenda", None, "confeccion-completa-maquila"),

    # PERSONALIZACIÓN
    ("bordado", "Bordado (por 1000 puntadas)", "personalizada", "flower-lotus", 120, 5.00, 1, "unidad", "bordadora", "bordado"),
    ("estampado", "Estampado DTF/sublimación (por unidad)", "personalizada", "stamp", 121, 8.00, 1, "unidad", "prensa-termica", "estampado"),
]


# COSTOS DE MAQUILAJE POR PRENDA (precio total por prenda armada, no suma de operaciones)
# Solicitado por Percy 2026-12-05: polo básico S/ 2.50, polo con tapeta S/ 2.75
COSTOS_MAQUILAJE = {
    "polo-basico": 2.50,
    "polo-polo": 2.75,
    "casaca-bomber": 8.00,
    "pantalon-jogger": 6.00,
    "jean-clasico": 9.00,
    "camisa-casual": 10.00,
    "blusa-manga-corta": 5.00,
    "vestido-casual": 7.00,
    "polera-hoodie": 8.00,
    "buzo-cuello-redondo": 6.50,
    "short-bermuda": 5.00,
    "leggings-deportivo": 4.00,
    "conjunto-bebe": 5.50,
    "uniforme-polo": 3.50,
    "chompa-punto": 7.00,
    "gorra-bordada": 4.00,
    "conjunto-lenceria": 6.00,
}


# RECETAS POR PRENDA (operaciones en orden + veces)
RECETAS = {
    "polo-basico": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-corta", 2, 30), ("basta-manga", 2, 31), ("despunte-cisa", 2, 32),
        ("basta", 1, 40), ("limpieza-hilos", 1, 41), ("planchado", 1, 42),
        ("control-calidad", 1, 50), ("etiquetado", 1, 51), ("empaque", 1, 52),
    ],
    "polo-polo": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-camisero", 1, 20), ("cuello-pie", 1, 21), ("tapeta-hombro", 1, 22), ("pegado-tapeta", 1, 23), ("despunte-cuello", 1, 24),
        ("manga-corta", 2, 30), ("basta-manga", 2, 31), ("despunte-cisa", 2, 32),
        ("basta", 1, 40), ("limpieza-hilos", 1, 41), ("planchado", 1, 42),
        ("ojal-boton", 1, 50), ("control-calidad", 1, 51), ("etiquetado", 1, 52), ("empaque", 1, 53),
    ],
    "casaca-bomber": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("corte-forro", 1, 3), ("habilitado", 1, 4), ("marcado", 1, 5),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("manga-larga", 2, 20), ("puno", 2, 21), ("tapeta-manga", 2, 22), ("despunte-puno", 2, 23),
        ("cierre", 1, 30), ("bolsillo-welt", 2, 31), ("capucha", 1, 32), ("forro", 1, 33),
        ("basta", 2, 40), ("pretina", 1, 41), ("elastico", 1, 42),
        ("limpieza-hilos", 1, 50), ("planchado", 1, 51), ("control-calidad", 1, 52), ("etiquetado", 1, 53), ("empaque", 1, 54),
    ],
    "pantalon-jogger": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("bolsillo-parche", 2, 10), ("cerrado-cuerpo", 2, 11), ("union-piernas", 1, 12), ("entrepierna", 1, 13),
        ("pretina", 1, 20), ("elastico", 1, 21), ("jareta", 1, 22),
        ("basta", 2, 30), ("presillas", 5, 31),
        ("limpieza-hilos", 1, 40), ("planchado", 1, 41), ("control-calidad", 1, 42), ("etiquetado", 1, 43), ("empaque", 1, 44),
    ],
    "jean-clasico": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("bolsillo-parche", 2, 10), ("bolsillo-monedero", 1, 11), ("cerrado-cuerpo", 2, 12), ("union-piernas", 1, 13), ("entrepierna", 1, 14),
        ("pretina", 1, 20), ("bragueta", 1, 21), ("presillas", 5, 22), ("remaches", 6, 23),
        ("basta", 2, 30), ("ojales", 1, 31), ("botones", 1, 32),
        ("limpieza-hilos", 1, 40), ("planchado", 1, 41), ("control-calidad", 1, 42), ("etiquetado", 1, 43), ("empaque", 1, 44),
    ],
    "camisa-casual": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("corte-forro", 1, 3), ("habilitado", 1, 4), ("marcado", 1, 5),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11), ("canesu", 1, 12),
        ("cuello-camisero", 1, 20), ("cuello-pie", 1, 21), ("tapeta-hombro", 1, 22), ("pegado-tapeta", 1, 23),
        ("manga-larga", 2, 30), ("puno", 2, 31), ("tapeta-manga", 2, 32), ("despunte-puno", 2, 33),
        ("bolsillo", 1, 40), ("basta", 1, 41),
        ("ojales", 7, 50), ("botones", 7, 51),
        ("limpieza-hilos", 1, 60), ("planchado", 1, 61), ("control-calidad", 1, 62), ("etiquetado", 1, 63), ("empaque", 1, 64),
    ],
    "blusa-manga-corta": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11), ("pinzas", 2, 12),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-corta", 2, 30), ("basta-manga", 2, 31),
        ("basta", 1, 40), ("cinta-basta", 2, 41), ("presillas", 2, 42),
        ("ojales", 5, 50), ("botones", 5, 51),
        ("limpieza-hilos", 1, 60), ("planchado", 1, 61), ("control-calidad", 1, 62), ("etiquetado", 1, 63), ("empaque", 1, 64),
    ],
    "vestido-casual": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("corte-forro", 1, 3), ("habilitado", 1, 4), ("marcado", 1, 5),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-corta", 2, 30), ("basta-manga", 2, 31),
        ("cierre-invisible", 1, 40), ("forro", 1, 41), ("basta", 1, 42),
        ("pinzas", 2, 50), ("bolsillo-welt", 2, 51),
        ("limpieza-hilos", 1, 60), ("planchado", 1, 61), ("control-calidad", 1, 62), ("etiquetado", 1, 63), ("empaque", 1, 64),
    ],
    "polera-hoodie": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("manga-larga", 2, 20), ("puno", 2, 21), ("despunte-puno", 2, 22),
        ("capucha", 1, 30), ("bolsillo-canguro", 1, 31),
        ("basta", 1, 40), ("pretina", 1, 41), ("elastico", 1, 42),
        ("limpieza-hilos", 1, 50), ("planchado", 1, 51), ("control-calidad", 1, 52), ("etiquetado", 1, 53), ("empaque", 1, 54),
    ],
    "buzo-cuello-redondo": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-larga", 2, 30), ("puno", 2, 31), ("despunte-puno", 2, 32),
        ("basta", 1, 40), ("pretina", 1, 41), ("elastico", 1, 42),
        ("limpieza-hilos", 1, 50), ("planchado", 1, 51), ("control-calidad", 1, 52), ("etiquetado", 1, 53), ("empaque", 1, 54),
    ],
    "short-bermuda": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("bolsillo-parche", 2, 10), ("cerrado-cuerpo", 2, 11), ("union-piernas", 1, 12), ("entrepierna", 1, 13),
        ("pretina", 1, 20), ("bragueta", 1, 21), ("presillas", 5, 22), ("jareta", 1, 23),
        ("basta", 2, 30),
        ("limpieza-hilos", 1, 40), ("planchado", 1, 41), ("control-calidad", 1, 42), ("etiquetado", 1, 43), ("empaque", 1, 44),
    ],
    "leggings-deportivo": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("cerrado-cuerpo", 2, 10), ("entrepierna", 1, 11),
        ("pretina", 1, 20), ("elastico", 1, 21),
        ("basta", 2, 30),
        ("limpieza-hilos", 1, 40), ("planchado", 1, 41), ("control-calidad", 1, 42), ("etiquetado", 1, 43), ("empaque", 1, 44),
    ],
    "conjunto-bebe": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-larga", 2, 30), ("puno", 2, 31), ("despunte-puno", 2, 32),
        ("union-piernas", 1, 40), ("entrepierna", 1, 41), ("pretina", 1, 42), ("elastico", 1, 43),
        ("ojales", 3, 50), ("botones", 3, 51), ("remaches", 2, 52),
        ("limpieza-hilos", 1, 60), ("planchado", 1, 61), ("control-calidad", 1, 62), ("etiquetado", 1, 63), ("empaque", 1, 64),
    ],
    "uniforme-polo": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21), ("despunte-cuello", 1, 22),
        ("manga-corta", 2, 30), ("basta-manga", 2, 31), ("despunte-cisa", 2, 32),
        ("bolsillo", 1, 40), ("presillas", 5, 41),
        ("basta", 1, 50), ("limpieza-hilos", 1, 51), ("planchado", 1, 52),
        ("bordado", 1, 60), ("control-calidad", 1, 61), ("etiquetado", 1, 62), ("empaque", 1, 63),
    ],
    "chompa-punto": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3), ("marcado", 1, 4),
        ("hombreado", 2, 10), ("cerrado-cuerpo", 2, 11),
        ("cuello-redondo", 1, 20), ("vivo-cuello", 1, 21),
        ("manga-larga", 2, 30), ("puno", 2, 31), ("basta-manga", 2, 32),
        ("basta", 1, 40), ("limpieza-hilos", 1, 41), ("planchado", 1, 42),
        ("control-calidad", 1, 50), ("etiquetado", 1, 51), ("empaque", 1, 52),
    ],
    "gorra-bordada": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("habilitado", 1, 3),
        ("hombreado", 4, 10), ("cerrado-cuerpo", 4, 11),
        ("cierre", 1, 20), ("ojales", 4, 21),
        ("bordado", 1, 30),
        ("control-calidad", 1, 40), ("etiquetado", 1, 41), ("empaque", 1, 42),
    ],
    "conjunto-lenceria": [
        ("patronaje", 1, 1), ("corte-tela", 1, 2), ("corte-forro", 1, 3), ("habilitado", 1, 4), ("marcado", 1, 5),
        ("elastico", 4, 10), ("ribete", 4, 11), ("forro", 2, 12),
        ("ojales", 6, 20), ("botones", 6, 21),
        ("limpieza-hilos", 1, 30), ("planchado", 1, 31), ("control-calidad", 1, 32), ("etiquetado", 1, 33), ("empaque", 1, 34),
    ],
}


class Command(BaseCommand):
    help = 'Siembra la base de datos con prendas, operaciones, costos y recetas de armado reales del mercado peruano'

    def add_arguments(self, parser):
        parser.add_argument('--borrar', action='store_true', help='Borra todo antes de sembrar')

    def handle(self, *args, **options):
        if options['borrar']:
            self.stdout.write('Borrando datos existentes...')
            RecetaOperacion.objects.all().delete()
            RecetaPrenda.objects.all().delete()
            CostoOperacion.objects.all().delete()
            OperacionArmado.objects.all().delete()
            PrendaArmado.objects.all().delete()

        # Caches para lookups
        prenda_catalogo_cache = {p.nombre: p for p in Prenda.objects.all()}
        servicio_cache = {s.slug: s for s in Servicio.objects.all()}
        maquina_cache = {m.slug: m for m in TipoMaquina.objects.all()}

        # 1. Crear PrendaArmado vinculando al catálogo
        # NOTA: Usamos codigo como criterio único, no prenda_catalogo, porque
        # puede haber múltiples prendas con el mismo nombre de catálogo
        # (ej: "Polos básico" y "Polo polo" ambos llaman "Polos" en el catálogo)
        self.stdout.write('Creando PrendaArmado...')
        prendas_armado = {}
        for nombre_cat, codigo, icono, orden, descripcion in PRENDAS_BASE:
            catalogo = prenda_catalogo_cache.get(nombre_cat)
            if not catalogo:
                self.stdout.write(self.style.WARNING(f'  Catálogo no encontrado: {nombre_cat}'))
                continue

            pa, created = PrendaArmado.objects.update_or_create(
                codigo=codigo,
                defaults={
                    'prenda_catalogo': catalogo,
                    'icono': icono,
                    'orden': orden,
                    'descripcion': descripcion,
                    'activa': True,
                }
            )
            prendas_armado[codigo] = pa
            status = 'Creado' if created else 'Actualizado'
            self.stdout.write(f'  [{status}] {pa.prenda_catalogo.nombre} ({codigo})')
        if 'polo-basico' not in prendas_armado:
            self.stdout.write(self.style.WARNING('  ¡Advertencia! polo-basico no se creó correctamente'))

        # 2. Crear OperacionArmado globales (una vez, reutilizables)
        self.stdout.write('Creando OperacionArmado...')
        ops_cache = {}
        for codigo, nombre, grupo, icono, orden_global, precio_ref, veces_default, unidad, maquina_slug, servicio_slug in OPERACIONES_BASE:
            servicio = servicio_cache.get(servicio_slug)
            maquina = maquina_cache.get(maquina_slug)

            # La operación se crea sin prenda específica (se asigna en receta)
            # Pero para el admin queremos que pertenezca a una prenda base
            # Usamos la primera prenda como "plantilla" de la operación
            prenda_base = next(iter(prendas_armado.values())) if prendas_armado else None

            op, created = OperacionArmado.objects.update_or_create(
                codigo=codigo,
                defaults={
                    'prenda': prenda_base,
                    'nombre': nombre,
                    'descripcion': '',
                    'orden': orden_global,
                    'grupo': grupo,
                    'icono': icono,
                    'servicio_ref': servicio,
                    'maquina_requerida': maquina,
                    'veces_default': veces_default,
                    'unidad': unidad,
                    'activa': True,
                    'es_obligatoria': True,
                }
            )
            ops_cache[codigo] = op
            if created:
                self.stdout.write(f'  [OK] {op.nombre} ({grupo}) - S/ {precio_ref:.2f}')

        # 3. Crear CostoOperacion (referencia global)
        self.stdout.write('Creando CostoOperacion (referencia mercado)...')
        for codigo, nombre, grupo, icono, orden_global, precio_ref, veces_default, unidad, maquina_slug, servicio_slug in OPERACIONES_BASE:
            op = ops_cache.get(codigo)
            if not op:
                continue
            CostoOperacion.objects.update_or_create(
                operacion=op,
                defaults={
                    'valor': precio_ref,
                    'moneda': 'PEN',
                    'fuente': 'global',
                    'notas': 'Referencia mercado Gamarra/Lima 2024-25',
                }
            )

        # 4. Crear Recetas por prenda (vincular operaciones a cada prenda con sus veces/orden específicos)
        self.stdout.write('Creando RecetaPrenda y RecetaOperacion...')
        for prenda_codigo, ops_receta in RECETAS.items():
            prenda = prendas_armado.get(prenda_codigo)
            if not prenda:
                self.stdout.write(self.style.WARNING(f'  Prenda no encontrada: {prenda_codigo}'))
                continue

            receta, _ = RecetaPrenda.objects.update_or_create(prenda=prenda)

            total_ops = 0
            costo_total = 0

            for op_codigo, veces, orden in ops_receta:
                op = ops_cache.get(op_codigo)
                if not op:
                    self.stdout.write(self.style.WARNING(f'    Operación no encontrada: {op_codigo}'))
                    continue

                costo_op = getattr(op, 'costo', None)
                valor = float(costo_op.valor) if costo_op else 0
                subtotal = valor * veces
                costo_total += subtotal
                total_ops += 1

                RecetaOperacion.objects.update_or_create(
                    receta=receta,
                    operacion=op,
                    defaults={
                        'veces': veces,
                        'orden': orden,
                        'notas': '',
                        'es_opcional': False,
                    }
                )

            # Actualizar totales en la receta
            # Usar costo de maquilaje (precio total por prenda armada) en lugar de suma de operaciones
            costo_maquilaje = COSTOS_MAQUILAJE.get(prenda_codigo, costo_total)
            receta.total_operaciones = total_ops
            receta.costo_referencia_total = costo_maquilaje
            receta.save()

            self.stdout.write(f'  [OK] {prenda.prenda_catalogo.nombre}: {total_ops} ops, S/ {costo_total:.2f} (suma ops) == S/ {costo_maquilaje:.2f} (maquilaje)')

        self.stdout.write(self.style.SUCCESS('\n[OK] Armado de prendas sembrado correctamente'))
        self.stdout.write(f'  - {PrendaArmado.objects.count()} prendas')
        self.stdout.write(f'  - {OperacionArmado.objects.count()} operaciones base')
        self.stdout.write(f'  - {CostoOperacion.objects.count()} costos referenciales')
        self.stdout.write(f'  - {RecetaPrenda.objects.count()} recetas')
        self.stdout.write(f'  - {RecetaOperacion.objects.count()} operaciones en recetas')