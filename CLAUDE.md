# ChambaTex: contexto del proyecto

> Léelo antes de tocar el código. El detalle técnico (cómo correrlo, arquitectura, seguridad) está en `README.md`.

## Qué es
ChambaTex ("La chamba textil, al toque") es **la web que concentra toda la información del rubro textil peruano**
(Lima y Gamarra primero), y desde ahí **vende servicios** a todos los que trabajan en él.
Funciona como un Airbnb del mundo textil: fichas públicas con fotos y reseñas, búsqueda con filtros, contacto y confianza.

**No es Hipertex.** Es un proyecto aparte, con marca neutral, para que también entren los competidores.
No se usa la marca de Hipertex ni se registra en la Central (:8000). Sí se aplican sus criterios de calidad.

## Para quién (y qué gana cada uno)
| Público | Qué busca | Qué le vendemos |
|---|---|---|
| **Clientes / marcas / emprendedores** | Quién le confecciona, a qué precio, si es confiable | Encontrar taller o servicio, comparar, pedir cotización |
| **Talleres** | Más pedidos y personal | Ficha destacada, avisos, planes |
| **Personal (maquinistas, operarios)** | Chamba | Perfil con reseñas, ver avisos de "taller busca personal" |
| **Proveedores de servicios** (bordado, estampado, corte, ojal y botón, lavandería…) | Clientes | Ficha, destacados por zona |
| **Proveedores de máquinas, telas e insumos** | Vender | Ficha y catálogo (por construir) |

La idea central: **cada visita se vuelve un contacto o una venta.** La información gratis atrae al público
y los planes pagados (avisos, destacados) sostienen el negocio.

## Cómo gana dinero
- Avisos: Gratis 1 · 20 avisos por S/ 10 · ilimitado S/ 30 al mes (precios editables en el admin).
- Pago por Yape/Plin manual: captura → el admin aprueba → plan activo. Pasarela automática cuando haya volumen.
- A futuro: fichas destacadas por zona, estadísticas para el dueño de la ficha, publicidad de proveedores.

## Qué ya existe (módulos Django)
- `guia` (15-11-2026): **portada hub** en `/` que reparte a cada público, buscador global `/buscar/` (lleva a la sección
  con más resultados), **precios de referencia** `/precios/` (editables en el admin + rangos de «Ayúdame a cotizar»),
  **guías, trámites y ferias** `/guias/` y **por zonas** `/zonas/`.
- `directorio`: fichas de talleres, maquinistas, servicios (proveedores) y **tiendas** (máquinas, telas e insumos,
  catálogo `Rubro`); filtros con conteos; reclamo de ficha.
- `resenas`: reseñas en 4 puntos según el tipo de ficha, promedio bayesiano.
- `avisos`: avisos con planes y pagos Yape.
- `comunidad`: preguntas y "Ayúdame a cotizar".
- `cuentas`: ingreso con celular + SMS. Roles: taller, maquinista, proveedor, tienda, marca, cliente
  (marca y cliente no tienen ficha: `usuario.tiene_ficha_propia`).
- Talleres importados del buscador de Hipertex como fichas **sin reclamar** (sin nombre ni celular visible).

## Hacia dónde va (pendiente, a decidir con el usuario)
- Cargar **precios reales** en el admin (los de `sembrar_demo` dicen «Ejemplo») y ferias reales con fecha y enlace oficial.
- **Mapa de galerías de Gamarra**; páginas SEO "servicio × zona".
- Avisos por WhatsApp (reseñas, respuestas), estadísticas para el dueño, fichas destacadas por zona.
- Pasarela de pago cuando haya volumen.

## Reglas de trabajo
- Responder al usuario en español, simple.
- Calidad como la Central de Hipertex (`D:\proyectos\hipertex\_ui-system\GUIA_DISENO.md` §9): montos `S/ 1,500.00`,
  filtros con botón + chips + conteos, errores junto al campo, Deshacer, glifo oficial de WhatsApp, objetivos de 44 px,
  claro/oscuro, datos editables en el admin.
- Antes de entregar: pasan las pruebas (`manage.py test tests`), se prueba en el navegador (escritorio, celular, oscuro),
  se revisa con el council y se manda a **@Pc_percy_bot** la captura ANTES y DESPUÉS con el cambio marcado,
  más comparación y zoom si es pequeño o hay varios, en 1440×900 y 390×844 (también texto/CSS).
  Usa `python D:\proyectos\herramientas\enviar_telegram.py ... --comparar --zoom`. Sin captura no está terminado.
- El celular nunca va en el HTML; los datos personales siguen la Ley 29733.
- Corre en http://127.0.0.1:8100 (`INICIAR_CHAMBATEX.bat`).

## Coordinación entre agentes (OBLIGATORIO)
Claude, Hermes y OpenCode trabajan en este proyecto. Antes de editar, sigue `D:\proyectos\COORDINACION_AGENTES.md`:
1. Lee `.agentes\en_curso.md` y el final de `.agentes\bitacora.md`. Si otro agente está con los mismos archivos
   (menos de 3 h), no los toques: pregunta a Percy.
2. Anota tu línea en `en_curso.md`, deja respaldo `.bak.AAAAMMDD` antes de editar y no reviertas ni reinicies
   lo que hizo o lanzó otro agente.
3. Al terminar, escribe en `bitacora.md` qué cambiaste y borra tu línea de `en_curso.md`.

## Actualización de leads: antes de tocarla
Lee en `AGENTS.md` la sección «Actualización de leads: lo que NO se debe hacer» antes de editar `scripts\*.ps1`, los
importadores o `actualizacion.py`. La tarea corre con los archivos de esta carpeta, tengan commit o no.
