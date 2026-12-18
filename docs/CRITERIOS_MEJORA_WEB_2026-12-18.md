# Criterios integrales para mejorar ChambaTex

**Fecha:** 18 de diciembre de 2026  
**Uso:** lista de revisión para cada cambio, release y auditoría.

Este documento reúne los criterios más útiles para revisar una web completa. Cada criterio debe marcarse como **Pasa**, **Observado**, **Pendiente de evidencia** o **No aplica**. Un criterio no se considera aprobado solo porque “se ve bien”: debe existir una prueba o una evidencia reproducible.

## 1. Prioridad de trabajo

| Prioridad | Cuándo usarla | Tiempo de respuesta |
|---|---|---|
| P0 bloqueante | Seguridad, pérdida de datos, flujo principal roto, accesibilidad que impide usar una función. | Antes de publicar. |
| P1 alta | Conversión, confianza, pagos, contacto, navegación o móvil dañados. | En el siguiente release. |
| P2 media | Fricción repetida, contenido ambiguo, inconsistencia visual o rendimiento mejorable. | Planificada. |
| P3 baja | Pulido visual, microcopy o mejoras sin impacto inmediato. | Backlog. |

## 2. UX: utilidad y facilidad de uso

### Objetivo y propuesta

- La primera pantalla explica quién ayuda, qué problema resuelve y cuál es el siguiente paso.
- Cada página tiene una sola acción primaria visible.
- El texto evita jerga, promesas absolutas y datos que no se pueden demostrar.
- Los nombres de botones coinciden con la tarea: “Pedir cotización”, “Ver pedidos”, “Agregar máquina con foto”.
- El usuario entiende qué ocurrirá antes de enviar, pagar, publicar o contactar.

### Arquitectura y navegación

- La navegación sigue tareas reales, no la estructura interna de la base de datos.
- Hay una ruta clara de Inicio → búsqueda → resultados → detalle → contacto.
- Cada página tiene título único, encabezado principal y ubicación comprensible.
- Los enlaces de atrás, cancelar y volver conservan filtros y contexto.
- Las URL son descriptivas, estables y compartibles.
- No existen dos nombres para la misma tarea.
- Los estados vacíos ofrecen una siguiente acción útil.
- Los errores de permisos, sesión, cupo o datos faltantes explican cómo continuar.

### Búsqueda y filtros

- La búsqueda acepta palabras reales del usuario y tolera tildes, singular/plural y sinónimos.
- El resultado informa cuántos elementos hay y qué filtros están activos.
- Los filtros pueden quitarse individualmente y todos a la vez.
- El orden de resultados se explica y se conserva al navegar.
- El filtro móvil es equivalente al filtro de escritorio.
- Un resultado sin imagen, precio o verificación no inventa esos datos.
- Las páginas largas tienen paginación o carga progresiva con foco y estado anunciado.

### Formularios y conversión

- Cada campo tiene etiqueta visible, ejemplo y formato esperado.
- El teclado móvil adecuado aparece para teléfono, número, correo y precio.
- La validación ocurre cerca del campo y no borra datos válidos.
- El error indica cómo corregirlo.
- El éxito confirma qué se guardó y qué se puede hacer después.
- Las acciones destructivas piden confirmación y ofrecen deshacer si es posible.
- La carga muestra progreso y evita doble envío.
- El contacto no expone teléfonos privados en texto público.

## 3. UI: diseño visual y sistema de componentes

- Tipografía legible: tamaño base mínimo de 16 px para contenido normal.
- Jerarquía consistente de H1, H2, etiquetas, metadatos y llamadas a la acción.
- Contraste suficiente en texto, iconos, bordes, estados hover, focus, disabled y tema oscuro.
- Un mismo componente conserva forma, color, espaciado y comportamiento en todo el sitio.
- Los botones primarios se diferencian de enlaces secundarios y acciones peligrosas.
- Los estados tienen texto además de color: éxito, advertencia, error, pendiente, verificado y sin foto.
- Las tarjetas no dependen solo de hover para revelar información.
- Las imágenes tienen proporción estable para evitar saltos de layout.
- Los textos largos se cortan de forma segura y tienen acceso al contenido completo.
- Las barras fijas no cubren botones, focos, mensajes ni contenido anclado.
- El diseño funciona en 320, 390, 768, 1024 y 1440 px.
- El zoom del navegador no rompe la lectura ni obliga a scroll horizontal.

## 4. UA y accesibilidad: WCAG 2.2 AA

El objetivo recomendado es WCAG 2.2 AA. AA incluye todos los criterios de nivel A y AA; la conformidad se evalúa sobre páginas completas y sus variantes responsive. Referencia: [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/).

### Perceptible

- Todas las imágenes informativas tienen `alt` útil; las decorativas usan `alt=""` o `aria-hidden`.
- Los videos tienen controles, alternativa textual y subtítulos cuando contienen información hablada.
- El contenido no depende únicamente del color, forma, posición o sonido.
- Texto normal con contraste mínimo 4.5:1; texto grande 3:1.
- Componentes gráficos y bordes necesarios con contraste mínimo 3:1.
- El contenido refluye a 320 px y a zoom 400% sin pérdida de función.
- El usuario puede pausar, detener u ocultar movimiento que dure más de cinco segundos.

### Operable

- Todo se puede usar con teclado sin trampa de foco.
- El orden de foco sigue el orden visual y lógico.
- El foco es visible, no queda cubierto por barras fijas y vuelve al disparador al cerrar un diálogo.
- Los objetivos táctiles cumplen al menos 24×24 CSS px; para ChambaTex se mantiene 44×44 como margen operativo.
- Hay skip link y landmarks (`header`, `nav`, `main`, `aside`, `footer`).
- Los títulos y enlaces permiten entender el destino fuera de contexto.
- No se exige arrastrar: toda acción de drag tiene alternativa de botones o teclado.
- Los tiempos de sesión, cupos y expiraciones se anuncian y permiten recuperar el trabajo.

### Comprensible

- El idioma de la página se declara como español.
- El cambio de contexto ocurre solo después de una acción explícita.
- Los campos tienen instrucciones, ejemplos, errores y sugerencias de corrección.
- La autenticación no exige recordar datos innecesarios ni impide pegar contraseñas.
- Los mensajes de éxito/error se anuncian con `role="status"` o `aria-live`.
- Las etiquetas visibles coinciden con el nombre accesible del control.

### Robusto

- HTML válido y roles ARIA solo cuando el elemento nativo no resuelve la necesidad.
- Cada control tiene nombre, rol, estado y valor accesibles.
- Los widgets dinámicos funcionan con JavaScript activado y muestran un fallback comprensible cuando falla.
- Los cambios en resultados, filtros, chat y formularios se anuncian sin mover el foco sin motivo.
- La interfaz se prueba con al menos un lector de pantalla de escritorio y uno móvil.

## 5. Rendimiento y experiencia técnica

Objetivos de campo recomendados al percentil 75: **LCP ≤ 2.5 s**, **INP ≤ 200 ms** y **CLS ≤ 0.1**, según [Core Web Vitals](https://web.dev/articles/vitals).

- Medir móvil y escritorio por separado con datos reales.
- Servir imágenes en WebP/AVIF, con dimensiones y `loading="lazy"` fuera de pantalla.
- Preload solo para la imagen o fuente crítica.
- Evitar JavaScript bloqueante y dividir funcionalidades no usadas.
- Minificar y comprimir CSS, JS y HTML.
- Reservar espacio para imágenes, anuncios, fuentes y contenido asíncrono.
- Reducir consultas repetidas y usar caché para conteos y catálogos.
- Definir límites de paginación y timeouts para búsquedas y filtros.
- Probar 3G/4G lento, CPU móvil y pérdida temporal de red.
- Registrar errores frontend y backend sin guardar datos sensibles.

## 6. SEO y descubrimiento

Google recomienda contenido útil, URLs descriptivas, canonicalización, sitemap y datos estructurados válidos; referencia: [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide).

- `title`, descripción y H1 únicos por página.
- Canonical correcto para filtros, paginación y duplicados.
- `robots.txt` y sitemap coherentes con las páginas públicas.
- Enlaces internos que conecten categorías, zonas, oficios, fichas y guías.
- Datos estructurados solo cuando reflejan lo que realmente se ve.
- `Organization`, `BreadcrumbList`, `ItemList`, `ProfilePage`, `LocalBusiness` o `Product` solo con datos comprobables.
- Open Graph y Twitter/X cards con imagen, título y descripción.
- 404 útil, redirects permanentes para rutas antiguas y sin cadenas largas.
- No indexar páginas privadas, tokens, resultados vacíos ni parámetros sin valor SEO.
- Texto visible útil; no depender de contenido que solo aparece tras interacción JS.

## 7. Confianza, contenido y datos

- Cada afirmación de existencia, precio, disponibilidad, capacidad o verificación tiene fuente y fecha.
- Las máquinas se muestran solo con evidencia definida por el producto: foto propia, estado y propietario claros.
- Un avatar no se presenta como foto de un activo.
- Los precios de referencia indican rango, moneda, fecha, fuente y variación.
- Los sellos “verificado” explican qué se comprobó y cuándo.
- Los avisos importados identifican su origen sin exponer datos privados.
- Las fichas distinguen datos declarados por el usuario de datos revisados por ChambaTex.
- Las reseñas tienen reglas públicas, moderación y respuesta a conflictos.
- Los estados “nuevo”, “usado”, “en venta” y “disponible” tienen definición única.
- El copy no promete respuesta, cercanía o existencia que el sistema no puede garantizar.

## 8. Seguridad y privacidad

Usar OWASP Top 10 como lista mínima de riesgos; incluye control de acceso, fallos criptográficos, inyección, diseño inseguro, configuración, dependencias, autenticación, integridad, logging y SSRF. Referencia: [OWASP Top 10](https://top10.owasp.org/2021/).

- Control de acceso por objeto: un usuario no puede ver ni editar otro registro cambiando el ID.
- CSRF, cookies `Secure`, `HttpOnly`, `SameSite` y expiración de sesión correctas.
- Contraseñas con hash fuerte, rate limiting, recuperación segura y no enumeración de cuentas.
- Validación del lado servidor para todos los campos, uploads y parámetros.
- Protección contra XSS, SQL injection, SSRF, path traversal y subida de archivos peligrosos.
- MIME, extensión, tamaño y contenido de imágenes/videos validados.
- Secretos fuera del repositorio, logs y respuestas HTML.
- Headers: CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy` y `Permissions-Policy`.
- Dependencias actualizadas y revisadas con lockfile.
- Backups probados, migraciones reversibles y plan de rollback.
- Registro de eventos de seguridad sin teléfonos, tokens, documentos ni mensajes privados.
- Privacidad: finalidad, minimización, retención, eliminación y exportación de datos explicadas.

## 9. QA y release

- Tests unitarios de reglas de negocio.
- Tests de integración para permisos, formularios, pagos, cupos y contactos.
- E2E para los recorridos principales en móvil y escritorio.
- Prueba de regresión visual con capturas Antes/Después.
- Prueba de teclado y lector de pantalla.
- axe/Lighthouse y contraste automatizado.
- Smoke test de HTTP: 200/3xx esperados, sin 5xx ni recursos críticos 404.
- Migraciones comprobadas antes de publicar.
- `git diff --check` y árbol limpio.
- Deploy desde HEAD archivado sin `.git`, usando el script oficial.
- Verificación postdeploy de portada, directorio, máquinas, avisos, planes, precios, fichas, chat y salud.
- Capturas 1440×900 y 390×844 enviadas a Telegram con marca roja, comparativa y zoom.
- Bitácora actualizada y rollback documentado.

## 10. Métricas de producto

- Búsqueda iniciada → resultado útil.
- Resultado → ficha.
- Ficha → contacto.
- Pedido publicado → primera respuesta.
- Máquina vista → contacto.
- Registro iniciado → registro terminado.
- Plan visto → pago iniciado → pago confirmado.
- Error de formulario por campo.
- Abandono por página y dispositivo.
- Tiempo hasta primera respuesta y tasa de respuesta.
- Usuarios que vuelven en 7/30 días.
- Reportes, bloqueos, spam y conflictos por cada 1,000 contactos.

## 11. Definición de “listo para publicar”

Un cambio queda listo cuando pasa los criterios P0 y P1, tiene pruebas automatizadas y manuales, no rompe móvil ni teclado, conserva privacidad, tiene captura Antes/Después y está documentado en la bitácora. Si falla un criterio bloqueante, se corrige antes del deploy; si es P2/P3, queda registrado con responsable y fecha.

