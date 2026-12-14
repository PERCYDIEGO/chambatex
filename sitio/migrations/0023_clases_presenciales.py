"""Percy 14-12-2026: dos clases presenciales, «cómo sacar tu marca» (2 horas) y la extensa (5 horas, con requisito).
Temario propuesto por el council; fecha, lugar y precio quedan vacíos hasta que Percy los ponga en el Admin."""
from django.db import migrations

PRIMERO = dict(
    slug="saca-tu-marca-primeros-pasos", nombre="Saca tu marca: primeros pasos", icono="ph-tag", orden=1, presencial=True, duracion_min=120,
    gancho="Tienes la idea, pero no por dónde empezar. En 2 horas eliges tu primera prenda, a quién venderle y qué hacer después.", nivel="Desde cero, sin saber coser",
    aprenderas="""Contar tu marca en una frase
Saber a quién le vas a vender
Elegir una sola prenda para empezar
Entender el camino: muestra, taller y venta""",
    necesitas="""Una idea de lo que quieres vender
Cuaderno y lapicero""",
    temario="""# Tu idea en una frase | 10 min
Qué quieres vender y por qué te comprarían a ti
# A quién le vendes | 25 min
Cómo es tu cliente
Qué usa y dónde compra hoy
# Una sola prenda para empezar | 20 min
Por qué no conviene empezar con muchas
Elige la tuya
# Descanso | 10 min
# El camino de la muestra a la venta | 25 min
Muestra, taller, producción y venta
Quién hace cada parte
# Qué gastos aparecen | 20 min
Los más comunes, para que los tengas en cuenta
# Tu siguiente paso | 10 min
Tres tareas para tu semana
Preguntas""",
    proyecto="Una hoja llenada por ti: tu cliente, tu primera prenda, la lista de gastos que debes averiguar y tus 3 tareas de la semana.",
    resultado="Qué prenda haces primero, para quién es y qué te toca hacer esta semana.",
    dolores="""Quieres vender polos, casacas y buzos, y no te decides por ninguno.
Dices «es para todos» cuando te preguntan quién te va a comprar.
Piensas comprar tela sin saber qué otros gastos vienen.""",
    preguntas="""¿Tengo que saber coser? | No. Aquí decides qué vender y a quién. No es una clase de costura.
¿Y si todavía no tengo nombre para mi marca? | Ven igual. Solo necesitas una idea de lo que quieres vender.
¿Salgo con mi ropa hecha? | No. Sales con tu prenda elegida y tus próximos pasos.""")

SEGUNDO = dict(
    slug="saca-tu-marca-a-producir", nombre="Saca tu marca: a producir", icono="ph-tag", orden=2, presencial=True, duracion_min=300,
    gancho="Ya elegiste tu prenda. En 5 horas armas su ficha, estimas su costo y escribes tu pedido para cotizar con talleres.", nivel="Con tu prenda elegida",
    sin_requisito="""Qué prenda quieres hacer
A quién se la vas a vender
Qué pasos hay entre la muestra y la venta""",
    aprenderas="""Hacer la ficha técnica de tu prenda
Elegir tela y avíos
Estimar tu costo y tu precio
Cotizar y comparar talleres""",
    necesitas="""Tu prenda elegida: una foto, un dibujo o una muestra
Cuaderno, lapicero y la calculadora del celular""",
    temario="""# Revisamos tu prenda y tu cliente | 15 min
Ajustes antes de empezar
# La ficha técnica | 40 min
Medidas, costuras y detalles
Cómo la lee un taller
# Tela y avíos | 30 min
Elegir y probar antes de comprar
# Costo y precio | 40 min
Suma todo lo que gastas
Ponle un precio que cubra tus gastos
# Descanso | 25 min
# Cotiza con talleres | 35 min
Qué preguntar y cómo comparar
Aprobar la muestra
# Tu primer pedido | 25 min
Tallas, colores y cantidad
# Registro de marca, RUC y etiqueta | 30 min
Qué trámite va primero
# Fotos y texto para vender | 35 min
Con tu celular
Qué escribir de tu prenda
# Tu plan de trabajo | 25 min
Qué haces cada semana
Preguntas""",
    proyecto="La ficha de tu prenda, su costo y precio estimados, tu pedido de cotización escrito y tu plan de trabajo por semanas.",
    resultado="Tu pedido por escrito, para pedir lo mismo a varios talleres y comparar.",
    dolores="""El taller te pide medidas, tela y cantidad, y no sabes qué responder.
Pones el precio mirando a otros, sin saber cuánto te cuesta a ti.
Dos talleres te cotizan distinto y no sabes qué incluye cada uno.""",
    preguntas="""¿Me consiguen el taller? | No. Aprendes qué preguntar, cómo comparar y qué revisar en la muestra.
¿El costo será exacto? | Será un estimado. Lo ajustas cuando tengas los precios reales de tu tela y tu taller.
¿Tengo que saber coser? | No. Trabajamos en la ficha, el costo y el pedido de tu prenda.""")


def adelante(apps, schema_editor):
    Curso = apps.get_model("sitio", "Curso")
    for slug, orden in (("aprende-a-coser", 11), ("tu-taller", 12), ("crea-tu-marca", 13)):
        Curso.objects.filter(slug=slug, orden__lte=3).update(orden=orden)
    # council: «Crea tu marca» (curso de 21 clases) se confundía con las clases «Saca tu marca». Solo si nadie lo editó
    Curso.objects.filter(slug="crea-tu-marca", gancho="Define a quién le vendes, diseña tu primera colección y prepárala para la venta.").update(
        gancho="Para ir más a fondo: arma una colección de 6 prendas, paso a paso, y prepárala para la venta.")
    uno, _ = Curso.objects.get_or_create(slug=PRIMERO["slug"], defaults=PRIMERO)
    Curso.objects.get_or_create(slug=SEGUNDO["slug"], defaults={**SEGUNDO, "requisito": uno})


class Migration(migrations.Migration):
    dependencies = [("sitio", "0022_curso_presencial")]
    operations = [migrations.RunPython(adelante, migrations.RunPython.noop)]
