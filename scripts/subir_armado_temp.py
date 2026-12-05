#!/usr/bin/env python
"""
Script temporal para subir imágenes de armado a Supabase.
"""
import os

# Configurar SOLO las variables de entorno necesarias ANTES de django.setup()
os.environ['SUPABASE_URL'] = 'https://qrbqkacoesfjctldcwaz.supabase.co'
os.environ['SUPABASE_SERVICE_KEY'] = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFyYnFrYWNvZXNmamN0bGRjd2F6Iiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc5NDUwOTA4MCwiZXhwIjoyMTEwMDg1MDgwfQ.fzBw6SlsF26iSxzfMT-1cZhG5h25I2f9qMEH8GNShq8'
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from django.core.files.base import ContentFile
from django.conf import settings
from armado.models import PrendaArmado
from sitio.almacen_supabase import AlmacenSupabase

print('=' * 60)
print('SUBIENDO IMÁGENES DE ARMADO A SUPABASE')
print('=' * 60)

if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_KEY:
    print("ERROR: SUPABASE_URL o SUPABASE_SERVICE_KEY no configurados")
    exit(1)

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
print("=" * 60)