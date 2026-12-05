#!/bin/bash
# Script para ejecutar sembrar_armado en producción
# Percy debe tener DATABASE_URL configurado previamente
# Uso: source .env.produccion && ./ejecutar_sembrar_armado_produccion.sh

set -e

echo "Ejecutando sembrar_armado --borrar contra producción..."
echo "Database: $DATABASE_URL"

# Verificar que DATABASE_URL está definido
if [ -z "$DATABASE_URL" ]; then
    echo "ERROR: DATABASE_URL no está definido"
    echo "Ejecuta: export DATABASE_URL=tu_url_de_supabase"
    exit 1
fi

# Activar entorno virtual
if [ -d ".venv" ]; then
    source .venv/bin/activate || source .venv/Scripts/activate
fi

# Verificar conexión
python -c "
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.db import connection
with connection.cursor() as c:
    c.execute('SELECT 1')
print('Conexión: OK')
"

# Ejecutar sembrar_armado
python manage.py sembrar_armado --borrar