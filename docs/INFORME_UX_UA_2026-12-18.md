# Informe general de UX y UA — ChambaTex

**Fecha:** 18 de diciembre de 2026
**Rama:** `codex-review-fix-20261218`
**Commit:** `638c2a4`
**Alcance:** portada, directorio, máquinas, avisos, pedidos, planes, precios, fichas, armado, cursos, cuenta y chat.

## Resumen ejecutivo

ChambaTex tiene una base sólida para conectar talleres, maquinistas, proveedores, tiendas y marcas. La navegación principal está organizada por tareas, el directorio separa las categorías y la interfaz responsive conserva las acciones importantes en móvil.

La corrección de mayor impacto en esta revisión fue de confianza: una máquina sin fotografía ya no se presenta como evidencia pública de que existe.

| Área | Valoración manual | Resultado |
|---|---:|---|
| Claridad de tareas | 8.5/10 | “Pedidos de clientes” separa mejor compra, venta y directorio. |
| Arquitectura de información | 8.2/10 | La ruta Portada → Directorio/Avisos → Ficha/Contacto es clara. |
| Diseño visual | 8.4/10 | Sistema consistente de tarjetas, chips, bandas, botones y estados. |
| Móvil | 8.0/10 | La navegación inferior y los filtros mantienen las tareas principales. |
| Accesibilidad/UA | 7.8/10 | Buen foco, nombres accesibles y estados en vivo; falta prueba formal con lector de pantalla. |
| Confianza y datos | 8.7/10 | No afirma existencia de máquinas sin foto ni precios sin fuente confirmada. |
| Rendimiento percibido | 7.8/10 | Hay lazy loading, caché y paginación; faltan métricas de producción. |

**Resultado global estimado: 8.2/10.** Es una valoración manual, no una certificación WCAG ni un resultado de Lighthouse.

## Cambios aplicados

### Directorio y máquinas

- `/maquinas/` muestra solo máquinas registradas con foto propia.
- Máquinas sin foto no aparecen en filtros públicos, conteos, resultados ni módulos públicos de ficha.
- En ventas también se excluyen avisos y registros de máquinas sin imagen.
- El avatar del taller ya no sustituye la foto de la máquina.
- Las máquinas que maneja un maquinista se mantienen como habilidades declaradas, no como inventario verificable.
- Las fichas sin máquinas públicas ya no muestran una sección vacía de “Máquinas del taller”.
- Los conteos de tipo, marca y estado respetan la condición de foto.

### Avisos y pedidos

- “Busco taller (clientes)” se cambió por “Pedidos de clientes”.
- Encabezado, filtros, atajos y tarjetas usan el mismo lenguaje.
- La portada identifica que son marcas o emprendedores que buscan quién les confeccione.
- La explicación de cupos distingue WhatsApp de Messenger/comentario.

### Planes y precios

- La página de planes explica el cupo semanal de gratis, paquete, prueba e ilimitado.
- El mensaje de lanzamiento indica que el cupo gratis ampliado termina el 27/12/2026.
- `/precios/` ya no muestra cifras de referencia inventadas cuando no existen datos confirmados.
- El estado vacío dirige a pedir cotización o consultar costos de armado.

## Recorridos evaluados

### Marca que busca taller

La persona entra por la portada, elige “Pedidos de clientes”, ve avisos de clientes y abre el contacto. El cambio de nomenclatura elimina la confusión con “Busco taller” del directorio.

**Estado:** aprobado.
**Riesgo:** explicar en la primera visita que publicar un pedido no requiere ficha, mientras que ofrecer servicios sí puede requerirla.

### Taller que busca clientes

La persona entra a pedidos, revisa prendas, cantidad, zona, capacidad y ficha, y contacta desde el aviso o el directorio.

**Estado:** aprobado.
**Riesgo:** conservar una acción primaria de contacto visible en fichas largas, especialmente en móvil.

### Comprador de máquina

La persona entra a “Máquinas”, filtra por tipo, marca, estado, zona o precio y contacta solo resultados con imagen.

**Estado:** aprobado por confianza.
**Riesgo:** verificar en producción que la carga de fotos no deje conteos inconsistentes y que el estado vacío mantenga contexto.

### Usuario móvil

La barra inferior conserva Inicio, Directorio, Publicar, Avisos y Armado. Los filtros tienen panel móvil y los resultados mantienen el salto al contenido.

**Estado:** aprobado en revisión visual 390×844.
**Riesgo:** falta prueba con teclado externo, zoom al 200% y lector de pantalla móvil.

## Revisión de UA/accesibilidad

### Fortalezas verificadas en código

- Skip link al contenido principal.
- Navegación principal y móvil con nombres accesibles.
- Estados de página con `aria-current`.
- Filtros agrupados y etiquetados.
- Conteos dinámicos con `aria-live` y `role="status"`.
- Diálogos con título accesible, cierre y foco visual.
- Iconos decorativos con `aria-hidden="true"`.
- Imágenes de avisos y fichas con texto alternativo.
- Foco visible de 3 px y objetivos táctiles de al menos 44 px en la base CSS.
- Soporte para `prefers-reduced-motion`, tema claro/oscuro y forced colors.
- Errores de formularios junto al campo y estados `aria-invalid`.
- Tablas, listas, regiones y navegación con landmarks semánticos.

### Verificaciones pendientes antes de declarar UA completa

Estas verificaciones no se pudieron cerrar en esta sesión:

1. Recorrer los flujos principales con NVDA/JAWS o VoiceOver.
2. Ejecutar axe-core, Lighthouse y una prueba de contraste sobre la URL desplegada.
3. Confirmar que cada diálogo devuelve el foco al elemento que lo abrió.
4. Probar zoom al 200% y 400% sin pérdida de funciones.
5. Probar navegación completa solo con teclado, incluidos filtros, acordeones, chat y checkout.
6. Comprobar estados de carga, error de imagen y pérdida de red en móvil.
7. Medir LCP, CLS, INP y peso de imágenes en producción.

## Hallazgos priorizados

| Prioridad | Hallazgo | Impacto | Acción recomendada |
|---|---|---|---|
| Bloqueante operativo | El predeploy detecta migraciones pendientes y este entorno no puede conectar a Supabase:5432. | No se puede publicar ni verificar la versión final. | Ejecutar el script desde un entorno con salida TCP 5432; no saltarse la guardia. |
| Alta | Faltan capturas Después de producción y envío a Telegram. | El cambio no tiene evidencia final según la regla del proyecto. | Tras el deploy, capturar 1440×900 y 390×844, marcar cambios y enviar a `@Pc_percy_bot`. |
| Alta | No se ha hecho una pasada formal de lector de pantalla, axe y Lighthouse. | Puede quedar un problema de foco o nombre accesible sin detectar. | Ejecutar la matriz UA pendiente sobre la URL real. |
| Media | Si no queda ninguna máquina con foto, `/maquinas/` redirige a avisos de venta. | Puede sorprender a quien buscaba inventario de talleres. | Añadir un estado vacío contextual con enlaces a “Agregar máquinas con foto” y “Máquinas en venta”. |
| Media | La página de precios depende de referencias confirmadas. | El estado vacío es honesto, pero reduce contenido útil. | Incorporar rangos aprobados solo con fuente y fecha. |
| Media | Las fichas largas concentran mucha información antes del contacto. | Aumenta el desplazamiento en móvil. | Mantener o repetir CTA de contacto después de Confianza y Máquinas. |
| Baja | La suite registra rutas 404/405 esperadas en pruebas negativas. | Ensucia el log aunque no falla la suite. | Separar pruebas negativas o bajar logging durante la suite. |

## Evidencia y validación técnica

- Capturas Antes de máquinas, pedidos, planes, precios, talleres e inicio en escritorio y móvil: `D:\proyectos\chambatex_ux_evidencia_20261218`.
- Pruebas Django: **719 tests, todos OK**.
- `manage.py check`: sin problemas.
- `manage.py makemigrations --check --dry-run`: sin cambios.
- En la base local de la rama, `items_talleres()` devuelve 0 máquinas sin foto y `items_venta("maquina")` devuelve 2429 resultados con imagen.

## Preparación para deploy

La rama aislada está limpia y contiene el commit `638c2a4`. El comando autorizado es:

```powershell
chcp 65001 > $null
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
$env:AGENTE = "codex"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verificar_predeploy.ps1 -Aplicar -Desplegar
```

Debe ejecutarse desde `D:\proyectos\chambatex_review_fixes` o desde la rama que integre este commit, con acceso a Supabase. No usar `-IncluirSinCommit` ni hacer push para desplegar.

## Criterio de cierre

El trabajo queda cerrado cuando:

- el script termina con migraciones y deploy exitosos;
- la URL real responde en portada, directorio, máquinas, avisos, planes y precios;
- se valida escritorio/móvil y UA con la matriz pendiente;
- se envían a Telegram las capturas Antes/Después con comparativa y zoom.
