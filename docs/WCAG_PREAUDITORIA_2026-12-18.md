# Preauditoría WCAG 2.2 AA — ChambaTex

**Fecha:** 18 de diciembre de 2026  
**Rama:** `codex-review-fix-20261218`  
**Commit base:** `a5f27ec`  
**Estado:** preauditoría técnica; no es una certificación oficial.

## Alcance y criterio

Se revisaron plantillas, CSS, JavaScript, rutas y pruebas de ChambaTex para los recorridos de portada, directorio, máquinas, avisos, pedidos de clientes, planes, precios, fichas, armado, cursos, cuenta y chat.

El objetivo es WCAG 2.2 nivel AA. Según W3C, AA exige cumplir todos los criterios de nivel A y AA, en páginas completas y en sus variantes responsive; una afirmación de conformidad es responsabilidad del proveedor y no queda validada por usar el logotipo de W3C: [WCAG 2.2, requisitos de conformidad](https://www.w3.org/TR/WCAG22/#conformance-requirements).

## Resultado actual

| Resultado | Cantidad aproximada | Interpretación |
|---|---:|---|
| Evidencia favorable en código | 24 | Implementaciones presentes y revisadas manualmente. |
| Pendiente de prueba real | 11 | Requieren teclado, lector de pantalla, zoom, contraste o producción. |
| Bloqueo de release | 1 | No se puede validar la URL final porque el entorno no accede a Supabase:5432. |

**Conclusión:** la aplicación está preparada para una auditoría formal, pero no puede declararse todavía “WCAG 2.2 AA conforme”.

## Evidencia favorable

### Perceptible

- Imágenes de avisos y fichas incluyen `alt` descriptivo.
- Iconos decorativos tienen `aria-hidden="true"`.
- Existe tema claro/oscuro y soporte para forced colors.
- El CSS contempla foco visible, contraste de foco y reducción de movimiento.
- Las máquinas sin foto no se presentan como evidencia pública de existencia.

### Operable

- Skip link hacia el contenido.
- Navegación principal y barra móvil con etiquetas accesibles.
- Objetivos táctiles de al menos 44 px en la base CSS.
- Foco visible de 3 px en enlaces, botones, tarjetas y controles.
- Filtros disponibles en versión lateral y en diálogo móvil.
- `scroll-padding` reserva espacio para navegación inferior y CTA móvil.
- `prefers-reduced-motion` evita animaciones no esenciales.

### Comprensible

- Encabezados y atajos usan “Pedidos de clientes” en lugar de la etiqueta ambigua “Busco taller (clientes)”.
- Los filtros muestran el criterio activo y permiten quitarlo.
- Los formularios tienen mensajes de error próximos al campo.
- Los planes explican cupos y límites sin ocultar la diferencia entre canales.
- La página de precios no inventa cifras cuando no hay referencias confirmadas.

### Robusto

- Se usan landmarks, `aria-labelledby`, `aria-label`, `aria-current`, `role="status"` y `aria-live` en zonas dinámicas.
- Los diálogos tienen título, cierre y estructura semántica.
- El chat usa `role="log"` y estado anunciado para mensajes.
- Los resultados de filtros tienen región etiquetada y conteo vivo.

## Criterios que requieren prueba antes de afirmar AA

| Criterio | Prueba necesaria | Estado |
|---|---|---|
| 1.1.1 No textual | Revisar cada imagen, SVG, video y estado de error en páginas reales. | Pendiente con producción. |
| 1.3.1 Estructura | Recorrido con lector de pantalla y árbol de accesibilidad. | Parcialmente favorable; falta recorrido completo. |
| 1.4.3 Contraste | Medir texto normal, texto grande, estados hover/focus y tema oscuro con herramienta. | Pendiente de axe/Lighthouse. |
| 1.4.10 Reflow | Probar 320 px y zoom 400% sin scroll de dos dimensiones. | Pendiente. |
| 1.4.11 Contraste no textual | Medir bordes, controles, foco e iconos informativos. | Pendiente. |
| 2.1.1 Teclado | Completar portada, filtros, diálogos, chat, checkout y calculadora solo con teclado. | Pendiente. |
| 2.4.3 Orden del foco | Verificar foco en filtros móviles, modales, formularios y retorno al disparador. | Pendiente. |
| 2.4.7/2.4.11 Foco | Confirmar foco visible y no obstruido por barras fijas en cada viewport. | Parcialmente favorable; falta prueba real. |
| 2.4.10 Secciones | Confirmar jerarquía de encabezados en todas las plantillas. | Parcialmente favorable. |
| 2.5.8 Tamaño de objetivo | Medir controles generados por datos y acciones dentro de tarjetas. | Parcialmente favorable por CSS; falta medición. |
| 4.1.2 Nombre/rol/valor | Verificar widgets dinámicos y controles del chat con lector de pantalla. | Pendiente. |

## Pruebas ya ejecutadas

- Django: **719/719 pruebas OK**.
- `manage.py check`: OK.
- `manage.py makemigrations --check --dry-run`: sin cambios.
- `git diff --check`: limpio.
- Capturas responsive existentes: 1440×900 y 390×844 en `D:\proyectos\chambatex_ux_evidencia_20261218`.

Estas pruebas validan comportamiento del producto, pero no sustituyen una evaluación WCAG manual con tecnologías de asistencia.

## Plan para cerrar la preauditoría

1. Dar acceso TCP 5432 a Supabase y ejecutar `verificar_predeploy.ps1 -Aplicar -Desplegar`.
2. Abrir la URL real y ejecutar axe-core/Lighthouse sobre portada, directorio, máquinas, avisos, planes, precios, ficha, armado y chat.
3. Repetir cada página en 1440×900, 390×844, zoom 200% y zoom 400%.
4. Completar teclado sin ratón.
5. Completar NVDA/VoiceOver en navegación, filtros, formularios, modales y chat.
6. Corregir los hallazgos A/AA, repetir pruebas y generar una matriz de conformidad con URL, fecha, navegador, tecnología de asistencia y evidencia.
7. Solo después emitir una declaración de conformidad WCAG 2.2 AA o contratar una evaluación externa independiente.

## Dictamen

**Apto para continuar con auditoría formal: sí.**  
**Certificado WCAG 2.2 AA en este momento: no verificable todavía.**  
**Razón principal:** faltan pruebas de tecnología de asistencia y validación sobre la URL desplegada; además, el deploy está bloqueado por conectividad al backend de producción.

