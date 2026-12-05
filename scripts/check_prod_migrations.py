#!/usr/bin/env python
"""Verificar migraciones pendientes en producción."""
import os
import sys

# DATABASE_URL de producción (del .env.nube)
DATABASE_URL = "postgresql://postgres.qrbqkacoesfjctldcwaz:TaB7a2ZlpocW8-KiOPyEa7jiqYlcI_3u@aws-1-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DATABASE_URL"] = DATABASE_URL
os.environ["SECRET_KEY"] = "verificacion-local-no-produccion"
os.environ["DEBUG"] = "1"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django
django.setup()

from django.core.management import call_command

print("Verificando migraciones en producción...")
try:
    call_command("migrate", "--check", "--skip-checks", verbosity=1)
    print("OK: Todas las migraciones están aplicadas")
except Exception as e:
    print(f"PENDIENTE: {e}")
    sys.exit(1)