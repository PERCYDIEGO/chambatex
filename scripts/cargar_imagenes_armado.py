#!/usr/bin/env python
"""
Script para cargar imágenes de prendas al módulo Armado.
Genera imágenes placeholder con el nombre de cada prenda.

Uso: python scripts/cargar_imagenes_armado.py
"""
import os
import sys
import uuid
from io import BytesIO

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django
django.setup()

from PIL import Image, ImageDraw, ImageFont
from armado.models import PrendaArmado


# Configuración de colores (basado en el sistema de ChambaTex)
# Colores principales según GUIA_DISENO
COLOR_FONDO = (255, 255, 255)  # Blanco
COLOR_TEXTO = (51, 51, 51)     # Negro grisáceo
COLOR_ACCENTO = (240, 179, 74) # Dorado --brand-2
COLOR_ACCENTO_DARK = (210, 150, 60)

# Tamaño de las imágenes
TAMANO_PIXEL = 800


def generar_imagen_placeholder(texto, tamano=TAMANO_PIXEL):
    """Genera una imagen placeholder con el nombre de la prenda."""
    # Crear imagen con fondo blanco
    img = Image.new('RGB', (tamano, tamano), COLOR_FONDO)
    draw = ImageDraw.Draw(img)

    # Dibujar un contorno sutil
    draw.rectangle([0, 0, tamano-1, tamano-1], outline=(220, 220, 220), width=2)

    # Intentar usar una fuente, si no disponible usar la por defecto
    try:
        # Tamaño proporcional al ícono de la prenda
        font_size = min(tamano // 4, 48)
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except:
            font = ImageFont.truetype("DejaVuSans.ttf", font_size)
    except:
        font = ImageFont.load_default()

    # Calcular posición del texto (centrado)
    bbox = draw.textbbox((0, 0), texto, font=font)
    ancho_texto = bbox[2] - bbox[0]
    alto_texto = bbox[3] - bbox[1]
    x = (tamano - ancho_texto) // 2
    y = (tamano - alto_texto) // 2 - 10

    # Dibujar el texto
    draw.text((x, y), texto, fill=COLOR_TEXTO, font=font)

    # Guardar en bytes
    buffer = BytesIO()
    img.save(buffer, format='WEBP', quality=85)
    buffer.seek(0)

    return buffer


def cargar_imagenes():
    """Carga imágenes para todas las prendas de armado."""
    prendas = PrendaArmado.objects.all().order_by('orden')

    total = prendas.count()
    cargadas = 0
    saltadas = 0

    print(f"Procesando {total} prendas...")
    print("-" * 50)

    for prenda in prendas:
        nombre = prenda.prenda_catalogo.nombre
        codigo = prenda.codigo

        if prenda.imagen:
            print(f"[SALTADA] {nombre} ({codigo}) - ya tiene imagen")
            saltadas += 1
            continue

        # Generar imagen
        try:
            buffer = generar_imagen_placeholder(nombre)
            nombre_archivo = f"{uuid.uuid4().hex}.webp"

            # Guardar en el modelo
            prenda.imagen.save(nombre_archivo, buffer, save=True)

            print(f"[CARGADA] {nombre} ({codigo}) -> {prenda.imagen.name}")
            cargadas += 1
        except Exception as e:
            print(f"[ERROR] {nombre} ({codigo}): {e}")

    print("-" * 50)
    print(f"Total: {total} prendas")
    print(f"Cargadas: {cargadas}")
    print(f"Saltadas: {saltadas}")

    return cargadas, saltadas


if __name__ == "__main__":
    cargadas, saltadas = cargar_imagenes()
    print(f"\n✓ Proceso completado: {cargadas} imágenes cargadas")