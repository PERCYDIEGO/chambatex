# Percy 14-12-2026: los 3 cursos de /cursos/. Después se editan en el admin; correrla otra vez no pisa lo editado.
from django.db import migrations

CURSOS = [
    dict(slug="aprende-a-coser", nombre="Aprende a coser", nivel="Principiante", icono="ph-needle", orden=1,
         gancho="Enhebra, cose derecho y termina tu primera bolsa, aunque nunca hayas tocado una máquina.",
         aprenderas="Preparar la máquina: hilo, bobina y aguja\nHacer costuras rectas y parejas\nRematar bordes para que no se deshilachen\nResolver las fallas más comunes",
         necesitas="Una máquina de coser, propia o prestada\nTela de algodón e hilo\nTijera y alfileres",
         proyecto="Una bolsa de tela hecha por ti.",
         temario="""# Conoce tu máquina
Partes de la máquina y seguridad
Cómo enhebrar
Llenar y poner la bobina
Qué aguja e hilo usar según la tela
# Tus primeras puntadas
Costura recta
Curvas y esquinas
Zigzag
Rematar bordes
# Tu primera bolsa
Medir y cortar
Armar las piezas
Acabados
# Cuida tu máquina
Limpieza y aceite
Tensión del hilo
Cuándo llamar al técnico"""),
    dict(slug="tu-taller", nombre="Tu taller", nivel="Intermedio", icono="ph-factory", orden=2,
         gancho="Deja de cotizar al ojo: calcula tu tela, tus tiempos y tu precio.",
         aprenderas="Calcular cuánta tela necesitas\nSacar el costo real por prenda\nOrdenar la producción y calcular la fecha de entrega\nCotizar cubriendo todos tus costos",
         necesitas="Experiencia básica en confección\nCalculadora o Excel",
         proyecto="La cotización completa de un pedido de 48 polos.",
         temario="""# Arma tu taller
Espacio y personal
Recta, remalladora y recubridora
Cuánto puedes producir
# De la tela al corte
Tejido plano y tejido de punto
Cuántas prendas salen por kilo o metro
Tizado y tendido
Corte, etiquetado y merma
# Produce sin atrasos
Ficha técnica
Orden de operaciones
Medir tiempos
Plazo de entrega
# Calidad
Pruebas a la tela: lavado, color y motitas
Revisar costuras y acabados
Avíos y proveedores
# Costos y cotización
Gastos de todos los meses y gastos por pedido
Costo por prenda
Dos formas de poner tu ganancia
Cotizar y cerrar con el cliente"""),
    dict(slug="crea-tu-marca", nombre="Crea tu marca", nivel="Intermedio", icono="ph-storefront", orden=3,
         gancho="Define a quién le vendes, diseña tu primera colección y prepárala para la venta.",
         aprenderas="Definir a tu cliente ideal\nElegir telas para tu producto\nDiseñar una colección pequeña\nPoner precios y planear tu lanzamiento",
         necesitas="Una idea de marca\nNo hace falta saber coser",
         proyecto="Una colección de 6 prendas con ficha técnica y precio.",
         temario="""# Tu negocio
El mercado textil peruano
Vender por mayor o por menor
Tu negocio en una hoja: qué vendes, a quién y cómo ganas
Fortalezas y riesgos
# Tu cliente y tu marca
Tu cliente ideal
Tu competencia
Nombre, logo y estilo
# Elige tus telas
Algodón, poliéster y mezclas
Tipos de tejido
Pruebas antes de comprar
# Tu colección
Buscar inspiración
Colección pequeña o por entregas
Bocetos
Ficha técnica y muestra
# Produce y formaliza
Mínimos y cómo elegir taller
Costo y precio
Registro de marca
RUC e impuestos
# Lanza
Catálogo y fotos
Redes y canales de venta
Medir y mejorar"""),
]


def adelante(apps, schema_editor):
    Curso = apps.get_model("sitio", "Curso")
    for datos in CURSOS:
        Curso.objects.get_or_create(slug=datos["slug"], defaults={k: v for k, v in datos.items() if k != "slug"})


def cerrar_api(apps, schema_editor):
    """Supabase publica las tablas nuevas en su API: con RLS y sin políticas, nadie lee los celulares por ahí.
    Django entra como dueño de la tabla y no se ve afectado."""
    if schema_editor.connection.vendor == "postgresql":
        for tabla in ("sitio_interescurso", "sitio_curso"):
            schema_editor.execute(f'ALTER TABLE "{tabla}" ENABLE ROW LEVEL SECURITY')


class Migration(migrations.Migration):
    dependencies = [("sitio", "0018_cursos")]
    operations = [migrations.RunPython(cerrar_api, migrations.RunPython.noop),
                  migrations.RunPython(adelante, migrations.RunPython.noop)]
