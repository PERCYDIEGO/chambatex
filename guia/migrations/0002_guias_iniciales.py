"""Guías de arranque escritas por el equipo. Se editan o amplían desde el panel.
Son consejos generales del rubro: no llevan precios ni fechas, que cambian."""
from django.db import migrations
from django.utils.text import slugify

GUIAS = [
    ("guia", True, "Cómo mandar a confeccionar tus prendas, paso a paso",
     "Desde la muestra hasta la entrega: lo que tienes que tener listo para que el taller te cotice bien y te entregue a tiempo.",
     """Mandar a confeccionar sale bien cuando el taller sabe exactamente qué quieres. Estos son los pasos que siguen las marcas que ya lo hacen.

## 1. Ten una muestra o una ficha técnica
- Una prenda de muestra es lo más claro: el taller ve la tela, las costuras y los acabados.
- Si no tienes muestra, arma una ficha técnica: foto o dibujo, medidas por talla, tipo de tela y color, tipo de costura y acabados (etiqueta, estampado, bordado).
- Si no sabes hacer la ficha, en Servicios hay quienes hacen diseño, ficha técnica y moldes.

## 2. Define cantidades y tallas
- Di cuántas prendas por talla y por color. Esto cambia el precio y el tiempo.
- Pregunta el pedido mínimo del taller antes de seguir: muchos no aceptan pocas unidades.

## 3. Decide quién pone la tela y los avíos
- Solo mano de obra: tú llevas tela, hilos, etiquetas y avíos cortados o sin cortar.
- Servicio completo: el taller compra todo. Es más cómodo, pero pide el detalle de cada costo.

## 4. Pide una muestra de producción
Antes del pedido completo, pide que te hagan una o dos prendas con la tela final. Revísalas, lávalas y pruébatelas. Lo que apruebes es lo que se debe entregar.

## 5. Deja todo por escrito
- Precio por prenda, adelanto y saldo, fecha de entrega y qué pasa si hay prendas falladas.
- Un mensaje de WhatsApp con todo esto ya sirve como acuerdo.

## 6. Revisa al recibir
Cuenta las prendas, revisa costuras, medidas y manchas. Si algo falla, avísalo el mismo día con fotos."""),
    ("guia", True, "Qué preguntarle a un taller antes de dejarle tu pedido",
     "Diez preguntas cortas que te ahorran problemas de calidad, plazos y pagos.",
     """Antes de dejar tu pedido, haz estas preguntas. Si el taller responde claro y rápido, es buena señal.

## Sobre su trabajo
- ¿Qué prendas hacen más seguido? ¿Me pueden mostrar fotos o prendas hechas?
- ¿Qué máquinas tienen? (recta, remalladora, recubridora, collaretera, etc.)
- ¿Cuántas prendas sacan por semana?
- ¿Cuál es su pedido mínimo?

## Sobre el pedido
- ¿El precio es solo mano de obra o incluye tela e insumos?
- ¿Cuánto tiempo demoran desde que reciben todo?
- ¿Me hacen una muestra antes? ¿Cuánto cuesta?

## Sobre pagos y problemas
- ¿Cuánto es el adelanto y cuándo se paga el saldo?
- ¿Qué pasa si salen prendas falladas o falta tela?
- ¿Emiten boleta o factura?

En ChambaTex mira también las reseñas de cada taller: «Cumple plazos» y «Calidad» las califican personas que ya trabajaron con ellos."""),
    ("guia", False, "Cómo calcular cuánto cobrar por confeccionar una prenda",
     "Una forma simple de sacar tu precio por prenda para no trabajar a pérdida.",
     """Muchos talleres cobran «lo que cobra el de al lado» y terminan perdiendo. Así puedes sacar un precio propio.

## 1. Cuenta tus costos fijos del mes
- Alquiler, luz, agua, internet, mantenimiento de máquinas y tu propio sueldo.
- Divide el total entre los días que trabajas al mes: ese es tu costo por día.

## 2. Mide cuánto produces
Cuenta cuántas prendas de ese modelo sale por día en tu taller. Divide tu costo por día entre esa cantidad: es lo mínimo que te cuesta cada prenda en gastos fijos.

## 3. Suma el pago a tu personal
Si pagas a destajo, suma lo que pagas por cada operación de la prenda (pegado de mangas, cuello, basta, etc.).

## 4. Suma los insumos si los pones tú
Hilos, etiquetas, elástico, bolsas. No te olvides de la merma: siempre se pierde algo.

## 5. Agrega tu ganancia
Al total súmale tu margen. Compara con los Precios de referencia de ChambaTex para ver si estás dentro del mercado.

Si tu precio sale muy por encima del mercado, revisa tu producción por día: casi siempre es ahí donde se gana o se pierde."""),
    ("guia", False, "Pagar a tus maquinistas: destajo, jornal o sueldo",
     "Ventajas y cuidados de cada forma de pago para que tu personal se quede contigo.",
     """En el rubro se usan tres formas de pago. Ninguna es mejor siempre: depende del tipo de trabajo.

## Destajo (por prenda u operación)
- Se paga según lo que cada persona produce.
- Funciona bien con pedidos grandes y operaciones repetidas.
- Cuida la calidad: revisa antes de pagar y acuerda qué pasa con las prendas que hay que corregir.

## Jornal (por día)
- Pago fijo por día trabajado.
- Útil cuando hay muchos modelos distintos o muestras.
- Acuerda el horario y qué se espera producir en el día.

## Sueldo (mensual)
- Da estabilidad y ayuda a que el personal no se vaya en temporada alta.
- Cuando es un trabajo formal, corresponden los beneficios de ley: averigua en el portal del Ministerio de Trabajo qué te toca según tu régimen.

## Lo que más valoran los maquinistas
- Pago puntual, siempre el mismo día.
- Trabajo seguido, sin semanas muertas.
- Buen trato y máquinas en buen estado.

En ChambaTex los maquinistas califican a los talleres en «Paga puntual» y «Trato»: una buena reseña te ayuda a conseguir personal."""),
    ("normativa", False, "Formalizar tu taller: RUC y régimen tributario",
     "Lo básico para sacar tu RUC, elegir un régimen y poder dar boleta o factura.",
     """Formalizarte te permite trabajar con marcas y empresas que piden factura. Esto es lo básico; los detalles y montos cambian, así que confírmalos siempre en las fuentes oficiales.

## 1. Saca tu RUC
El RUC se tramita en SUNAT. Puedes hacerlo como persona natural con negocio o crear una empresa. Revisa los requisitos actualizados en sunat.gob.pe.

## 2. Elige tu régimen
En el Perú hay varios regímenes tributarios para negocios (Nuevo RUS, Régimen Especial, Régimen MYPE Tributario y Régimen General). Cada uno tiene topes de ingresos y obligaciones distintas, y no todos permiten emitir factura. Si dudas, consulta a un contador o en SUNAT antes de elegir.

## 3. Emite tus comprobantes
Hoy la mayoría de comprobantes son electrónicos. SUNAT tiene opciones gratuitas para emitir boletas y facturas.

## 4. Licencia de funcionamiento
Si tu taller atiende o produce en un local, la municipalidad de tu distrito puede pedirte licencia de funcionamiento y condiciones de seguridad. Pregunta en tu municipalidad.

## 5. Registro como micro o pequeña empresa
Existe un registro para micro y pequeñas empresas (REMYPE) que da acceso a beneficios laborales y programas del Estado. Infórmate en el portal del Ministerio de Trabajo.

Esta guía es informativa y no reemplaza la asesoría de un contador."""),
    ("normativa", False, "Etiquetas de tus prendas: qué deben decir",
     "Composición, talla, cuidados y origen: lo que conviene poner en la etiqueta de cada prenda.",
     """Una buena etiqueta evita reclamos y da confianza al cliente final.

## Lo que conviene incluir
- Composición de la tela (por ejemplo, 100 % algodón o 60 % algodón 40 % poliéster).
- Talla.
- Instrucciones de lavado y cuidado (temperatura, si se puede planchar o secar en secadora).
- País de fabricación.
- Nombre de la marca o del fabricante.

## Cuida la normativa
Existen normas peruanas sobre el etiquetado de prendas de vestir. Antes de vender en tiendas grandes o exportar, revisa qué te exigen y consulta las normas vigentes.

## Dónde mandarlas a hacer
En ChambaTex busca «Etiquetas y marquillas» en la sección Máquinas, telas e insumos."""),
]


def cargar(apps, schema_editor):
    Articulo = apps.get_model("guia", "Articulo")
    for cat, dest, titulo, resumen, cuerpo in GUIAS:
        Articulo.objects.get_or_create(slug=slugify(titulo)[:120], defaults={
            "categoria": cat, "destacado": dest, "titulo": titulo, "resumen": resumen, "cuerpo": cuerpo, "origen": "equipo"})


class Migration(migrations.Migration):
    dependencies = [("guia", "0001_initial")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
