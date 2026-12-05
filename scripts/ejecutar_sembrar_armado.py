#!/usr/bin/env python
"""Ejecutar sembrar_armado contra producción (Supabase).
Uso: python scripts/ejecutar_sembrar_armado.py --borrar

INSTRUCCIONES PARA PERCY:
1. Editar las variables DATABASE_URL y SECRET_KEY abajo con valores reales
2. Ejecutar: python scripts/ejecutar_sembrar_armado.py --borrar

O usar variables de entorno:
   set DATABASE_URL=<tu-url>
   set SECRET_KEY=<tu-secret-key>
   python scripts/ejecutar_sembrar_armado.py --borrar
"""
import os
import sys

# ============================================
# EDITAR ESTAS VARIABLES con valores reales de producción
# ============================================
# DATABASE_URL - obtener de .env.nube (línea DATABASE_URL o crear)
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:PASSWORD@aws-1-sa-east-1.pooler.supabase.com:6543/postgres?pgbouncer=true")

# SECRET_KEY - obtener de .env.nube o generar uno nuevo
SECRET_KEY = os.environ.get("SECRET_KEY", "GENERA_UN_SECRET_KEY_NUEVO_AQUI")

# ============================================
# Fin de variables a editar
# ============================================

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DATABASE_URL"] = DATABASE_URL
os.environ["SECRET_KEY"] = SECRET_KEY or "temp-local-no-produccion"
os.environ["DEBUG"] = "False"
os.environ["ALLOWED_HOSTS"] = "chambatex.pe,www.chambatex.pe"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django
django.setup()

from django.core.management import call_command

print("Ejecutando sembrar_armado --borrar contra producción...")
print(f"Database: {DATABASE_URL[:50]}...")

# Verificar conexión primero
from django.conf import settings
from django.db import connection
try:
    with connection.cursor() as c:
        c.execute("SELECT 1")
    print("Conexión: OK")
except Exception as e:
    print(f"ERROR de conexión: {e}")
    sys.exit(1)

# Ejecutar sembrar_armado
call_command("sembrar_armado", "--borrar", verbosity=1)