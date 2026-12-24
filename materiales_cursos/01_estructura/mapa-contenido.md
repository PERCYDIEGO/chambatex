# Mapa de Contenido - Sección /cursos/

## Origen: PDFs en `materiales_cursos/01_estructura/

### 1. CC CET.pdf - "Curso Completo CET"
- **Tema**: Curso completo de costura y ejecución textil
- **Nivel**: Principiante a intermedio
- **Contenido probable**:
  - Fundamentos de costura básica
  - Operaciones de máquina (recta, remalladora, overlock)
  - Técnicas de confección
  - Acabados y terminaciones
- **Para el curso "Aprende a coser"**: Sería la base

### 2. CET1.pdf - "Módulo 1 CET"
- **Tema**: Módulo introductorio de costura
- **Nivel**: Principiante
- **Contenido probable**:
  - Primeros pasos con la máquina
  - Puntadas básicas
  - Materiales y herramientas iniciales
- **Para el curso "Aprende a coser"**: Módulo 1

### 3. CET 2.pdf - "Módulo 2 CET"
- **Tema**: Módulo avanzado de costura
- **Nivel**: Intermedio
- **Contenido probable**:
  - Técnicas de prendas específicas
  - Cierres, ojal, botones
  - Trabajo con diferentes telas
- **Para el curso "Aprende a coser"**: Módulo 2

### 4. Fibras y tejidos.pdf - "Fibras y tejidos"
- **Tema**: Materiales textiles
- **Contenido probable**:
  - Tipos de fibras (naturales, sintéticas)
  - Propiedades de cada tipo
  - Cuidado y mantenimiento
  - Selección de tela por prenda
- **Para el curso "Crea tu marca"**: Módulo de selección de materiales

### 5. MUESTRARIO.png - "Muestra visual"
- **Uso**: Imagen de portada, tarjetas, ilustrativo
- **Dimensiones**: 1440×900 (escritorio) y 390×844 (móvil)
- **Integración**: Usar en templates de la sección /cursos/

## Mapeo a los 3 cursos de ChambaTex:

### Curso 1: "Aprende a coser"
- Basado en: CC CET.pdf + CET1.pdf + CET 2.pdf
- Módulos: 3 lecciones (básico, intermedio, avanzado)
- Nivel: Principiante a intermedio
- Resultado: Saber operar una máquina y confección básica

### Curso 2: "Tu taller"
- Basado en: Fibras y tejidos.pdf + conocimientos de producción
- Módulos: Configuración del taller, selección de materiales, producción
- Nivel: Intermedio
- Resultado: Cómo montar y operar un taller de confección

### Curso 3: "Crea tu marca"
- Basado en: Fibras y tejidos.pdf + aspectos empresariales
- Módulos: Posicionamiento, selección de proveedores, lanzamiento de marca
- Nivel: Intermedio/avanzado
- Resultado: Cómo crear y lanzar una marca de moda

## Integración técnica:

### Modelos necesitar (ya preparados):
- `Curso` en `sitio/models.py` con campos: nombre, slug, tipo, descripción, nivel, lecciones, horas_estimadas

### Templates necesarios (ya creados):
- `templates/cursos/listar.html` - Muestra los 3 cursos agrupados

### URLs (ya configuradas):
- `/cursos/` - Lista todos los cursos

### Pasos siguientes:
1. Extraer metadatos de los PDFs (títulos, descripciones)
2. Crear contenido específico para cada curso en el admin de Django
3. Subir imágenes representativas (MUESTRARIO.png)
4. Consejo council y capturas Telegram
5. Deploy a producción