"""Script para poblar la base de datos con los 3 cursos de /cursos/.

Ejecutar después de: python manage.py migrate
Esto crea 3 cursos basados en el mapa-contenido.md de materiales_cursos.
"""

import os
import django
import json

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chambatex.settings')
django.setup()

from sitio.models import Curso
from django.utils.text import slugify

def crear_cursos():
    """Crea los 3 cursos basados en el mapa de contenido."""

    cursos_data = [
        {
            "nombre": "Aprende a coser",
            "slug": "aprende-a-coser",
            "tipo": "aprender-a-coser",
            "nivel": "principiante",
            "lecciones": 3,
            "horas_estimadas": 20,
            "descripcion": "Curso introductorio de costura básica. Aprende a usar la máquina, puntadas fundamentales y confección de prendas simples. Basado en el módulo CET1 del curso CET de ChambaTex.",
        },
        {
            "nombre": "Tu taller",
            "slug": "tu-taller",
            "tipo": "tu-taller",
            "nivel": "intermedio",
            "lecciones": 4,
            "horas_estimadas": 30,
            "descripcion": "Cómo montar y gestionar un taller de confección. Selección de materiales, organización de producción, control de calidad y atención al cliente. Basado en el contenido de Fibras y tejidos de ChambaTex.",
        },
        {
            "nombre": "Crea tu marca",
            "slug": "crea-tu-marca",
            "tipo": "crea-marca",
            "nivel": "intermedio",
            "lecciones": 5,
            "horas_estimadas": 40,
            "descripcion": "Pasos para crear y lanzar tu propia marca de moda. Posicionamiento, selección de proveedores, registro y lanzamiento al mercado. Incluye módulo de Fibras y tejidos para toma de decisiones.",
        },
    ]

    for datos in cursos_data:
        # Verificar si ya existe
        slug = datos["slug"]
        if not Curso.objects.filter(slug=slug).exists():
            Curso.objects.create(
                nombre=datos["nombre"],
                slug=slug,
                tipo=datos["tipo"],
                nivel=datos["nivel"],
                lecciones=datos["lecciones"],
                horas_estimadas=datos["horas_estimadas"],
                descripcion=datos["descripcion"],
                activo=True,
            )
            print(f"✅ Curso creado: {datos['nombre']}")
        else:
            print(f"⏭️  Curso ya existe: {datos['nombre']}")

    print("\n--- Resumen ---")
    print(f"Total de cursos en base de datos: {Curso.objects.count()}")
    for c in Curso.objects.all().order_by("tipo", "nombre"):
        print(f"  - {c.nombre} ({c.get_tipo_display()}) - {c.nivel} - {c.lecciones} lecciones")


if __name__ == "__main__":
    crear_cursos()