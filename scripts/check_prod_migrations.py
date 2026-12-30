#!/usr/bin/env python
"""Verificar migraciones pendientes en producción."""
import os
import sys

# Se toma del entorno (Con-Nube de scripts/conexion_nube.ps1): ninguna clave va en el código
DATABASE_URL = os.environ.get("DATABASE_URL") or sys.exit("Falta DATABASE_URL: ejecútalo dentro de Con-Nube")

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