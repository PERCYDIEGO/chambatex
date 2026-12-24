# Materiales para Sección /cursos/ - ChambaTex

## Ubicación: `D:\proyectos\chambatex\materiales_cursos\`

## Estructura de carpetas:

```
materiales_cursos/
├── 01_estructura/          # PDFs originales y mapas
│   ├── CC CET.pdf          # Curso Completo CET (75MB) - Contenido base
│   ├── CET 2.pdf           # Módulo 2 CET (92MB) - Contenido avanzado
│   ├── CET1.pdf            # Módulo 1 CET (38MB) - Contenido básico
│   ├── Fibras y tejidos.pdf # Materiales textiles (55MB)
│   └── MUESTRARIO.png      # Imagen de muestra (4.6MB)
├── 02_guiones/             # Guiones para videos (por crear)
├── 03_contenido/           # Contenido textual extraído (por crear)
├── 04_recursos/            # Recursos adicionales (por crear)
├── 05_admin/               # Instrucciones para admin Django (por crear)
└── 06_imagenes/            # Imágenes usadas en la web
    └── MUESTRARIO.png      # Immuestra visual
```

## Integración con sección /cursos/

### 3 Cursos mapeados:

1. **Aprende a coser** (basado en CET1.pdf + CET 2.pdf + CC CET.pdf)
   - Módulos: 3 lecciones
   - Nivel: Principiante a intermedio

2. **Tu taller** (basado en Fibras y tejidos.pdf)
   - Módulos: Configuración y producción
   - Nivel: Intermedio

3. **Crea tu marca** (basado en Fibras y tejidos.pdf + aspectos empresariales)
   - Módulos: Posicionamiento y lanzamiento
   - Nivel: Intermedio/avanzado

## Archivos code ya preparados (no tocar):

- `sitio/models.py` - Modelo Curso creado
- `sitio/views_cursos.py` - Vista de lista
- `templates/cursos/listar.html` - Template web
- `sitio/urls_core.py` - URL `/cursos/`
- `directorio/migrations/0035_cursos.py` - Migración BD

## Próximos pasos:

1. **Extraer contenido** de los PDFs (títulos, descripciones, puntos clave)
2. **Crear entradas en el admin** de Django para cada curso
3. **Subir MUESTRARIO.png** como imagen representativa
4. **Council review** y capturas Telegram @Pc_percy_bot
5. **Deploy a producción**

## Nota importante:

Los PDFs son muy grandes (38-92MB). Se recomienda:
- Extraer solo el texto esencial
- No subir los PDFs completos a la web
- Usar capturas o resúmenes en la web
- Mantener los originales en la carpeta `01_estructura/` para referencia