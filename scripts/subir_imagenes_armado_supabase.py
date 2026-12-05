#!/usr/bin/env python
"""
Sube las imágenes de armado al bucket de Supabase Storage.
Ejecutar en producción con las credenciales de Supabase configuradas.

Uso: python scripts/subir_imagenes_armado_supabase.py
"""
import os
import sys
import json
import mimetypes
from io import BytesIO

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django
django.setup()

from django.core.files.base import ContentFile
from django.conf import settings
from armado.models import PrendaArmado

# Asegurar que .webp sea reconocido
mimetypes.add_type("image/webp", ".webp")


def subir_imagenes_armado():
    """Sube las imágenes de las prendas de armado a Supabase."""
    from sitio.almacen_supabase import AlmacenSupabase

    # Verificar que estamos en producción o con configuración de Supabase
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_KEY:
        print("ERROR: SUPABASE_URL o SUPABASE_SERVICE_KEY no configurados")
        return 0, 0

    almacen = AlmacenSupabase(bucket="media", publico=True)

    # Obtener las prendas con imagen
    prendas = PrendaArmado.objects.filter(activa=True).order_by('orden')

    total = prendas.count()
    subidas = 0
    existentes = 0
    errores = 0

    print(f"Procesando {total} prendas...")
    print("-" * 50)

    for prenda in prendas:
        if not prenda.imagen:
            print(f"[SIN IMAGEN] {prenda.prenda_catalogo.nombre} ({prenda.codigo})")
            continue

        nombre_archivo = prenda.imagen.name  # armado/fotos/<uuid>.webp
        ruta_local = prenda.imagen.path

        if not os.path.exists(ruta_local):
            print(f"[FALTA LOCAL] {prenda.prenda_catalogo.nombre} ({prenda.codigo}) - {ruta_local}")
            continue

        # Verificar si ya existe en Supabase
        if almacen.exists(nombre_archivo):
            print(f"[EXISTENTE] {prenda.prenda_catalogo.nombre} ({prenda.codigo}) - {nombre_archivo}")
            existentes += 1
            continue

        # Subir el archivo
        try:
            with open(ruta_local, 'rb') as f:
                contenido = f.read()

            # Usar el método save del Storage con ContentFile
            almacen.save(nombre_archivo, ContentFile(contenido))

            print(f"[SUBIDA] {prenda.prenda_catalogo.nombre} ({prenda.codigo}) -> {nombre_archivo}")
            subidas += 1
        except Exception as e:
            print(f"[ERROR] {prenda.prenda_catalogo.nombre} ({prenda.codigo}): {e}")
            import traceback
            traceback.print_exc()
            errores += 1

    print("-" * 50)
    print(f"Total: {total} prendas")
    print(f"Subidas: {subidas}")
    print(f"Existentes: {existentes}")
    print(f"Errores: {errores}")

    return subidas, errores


if __name__ == "__main__":
    subidas, errores = subir_imagenes_armado()
    print(f"\nProceso completado: {subidas} imágenes subidas")