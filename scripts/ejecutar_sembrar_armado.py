#!/usr/bin/env python
"""Ejecutar sembrar_armado contra producción (Supabase).
Uso: python scripts/ejecutar_sembrar_armado.py --borrar
"""
import os
import sys

# DATABASE_URL de producción (del .env.nube)
DATABASE_URL = "postgresql://postgres.qrbqkacoesfjctldcwaz:TaB7a2ZlpocW8-KiOPyEa7jiqYlcI_3u@aws-1-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DATABASE_URL"] = DATABASE_URL
os.environ["SECRET_KEY"] = "verificacion-local-no-produccion"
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