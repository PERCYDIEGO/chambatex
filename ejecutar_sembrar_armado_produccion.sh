#!/bin/bash
# Script para ejecutar sembrar_armado en producción (solo siembra, NO validaciones)
# Percy debe tener .env.produccion configurado previamente
# Uso: source .env.produccion && ./ejecutar_sembrar_armado_produccion.sh

set -e

echo "═══════════════════════════════════════════"
echo "  SEMILLAR ARMADO EN PRODUCCIÓN"
echo "═══════════════════════════════════════════"

# Cargar .env.produccion si existe y no está ya cargado
if [ -z "$DATABASE_URL" ] && [ -f ".env.produccion" ]; then
    echo "Cargando .env.produccion..."
    # shellcheck disable=SC1091
    source .env.produccion
fi

# Verificar DATABASE_URL
if [ -z "$DATABASE_URL" ]; then
    echo "❌ ERROR: DATABASE_URL no está definido"
    echo "   Ejecuta primero: source .env.produccion"
    exit 1
else
    # Mostrar solo host y DB para confirmación (ocultar contraseña)
    DB_DISPLAY=$(echo "$DATABASE_URL" | sed -E 's/:[^:]+@/:***@/')
    echo "✅ Base de datos: $DB_DISPLAY"
fi

# Verificar entorno virtual
if [ -d ".venv" ]; then
    echo "Activando entorno virtual..."
    # Git Bash en Windows usa .venv/Scripts/activate
    if [ -f ".venv/Scripts/activate" ]; then
        # shellcheck disable=SC1091
        source .venv/Scripts/activate
    elif [ -f ".venv/bin/activate" ]; then
        # shellcheck disable=SC1091
        source .venv/bin/activate
    fi
else
    echo "⚠️  Advertencia: no se encontró .venv, usando python del sistema"
fi

# Verificar que Django está disponible
if ! python -c "import django; print('Django:', django.get_version())" 2>/dev/null; then
    echo "❌ ERROR: Django no está instalado en el entorno activo"
    exit 1
fi

# Confirmación antes de borrar datos de producción
echo ""
echo "⚠️  ADVERTENCIA: Esto BORRARÁ todos los datos de armado en PRODUCCIÓN"
echo "   (PrendaArmado, OperacionArmado, CostoOperacion, RecetaPrenda, RecetaOperacion)"
echo ""
read -p "¿Continuar? (escribe 'SI' para confirmar): " CONFIRM
if [ "$CONFIRM" != "SI" ]; then
    echo "Cancelado."
    exit 0
fi

echo ""
echo "Ejecutando sembrar_armado --borrar..."
python manage.py sembrar_armado --borrar

echo ""
echo "═══════════════════════════════════════════"
echo "  ✅ COMPLETADO"
echo "═══════════════════════════════════════════"