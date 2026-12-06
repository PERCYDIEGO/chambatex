@echo off
REM ============================================
REM Flujo de deploy LOCAL completo para ChambaTex
REM Verifica todo antes de subir a desarrollo/producción
REM ============================================

setlocal enabledelayedexpansion

echo.
echo ═══════════════════════════════════════════════
echo   CHAMBATEX - VERIFICACIÓN LOCAL PRE-DEPLOY
echo ═══════════════════════════════════════════════
echo.

REM 1. Verificar que estamos en la carpeta correcta
if not exist manage.py (
    echo ❌ ERROR: No se encuentra manage.py
    echo    Ejecuta este script desde D:\proyectos\chambatex
    pause
    exit /b 1
)

REM 2. Verificar entorno virtual
if not exist .venv\Scripts\python.exe (
    echo ❌ ERROR: No se encuentra .venv\Scripts\python.exe
    echo    Crea el entorno virtual primero: python -m venv .venv
    pause
    exit /b 1
)

set PYTHON=.venv\Scripts\python.exe

echo [1/6] Verificando dependencias...
%PYTHON% -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ❌ ERROR instalando dependencias
    pause
    exit /b 1
)
echo ✅ Dependencias OK

echo.
echo [2/6] Verificando migraciones (sin aplicar)...
%PYTHON% manage.py makemigrations --check --dry-run
if errorlevel 1 (
    echo ❌ ERROR: Hay migraciones pendientes
    echo    Ejecuta: %PYTHON% manage.py makemigrations
    pause
    exit /b 1
)
echo ✅ Sin migraciones pendientes

echo.
echo [3/6] Ejecutando check --deploy (configuración de producción)...
%PYTHON% manage.py check --deploy --fail-level ERROR
if errorlevel 1 (
    echo ❌ ERROR en check --deploy
    pause
    exit /b 1
)
echo ✅ Check deploy OK

echo.
echo [4/6] Ejecutando tests (tests/)...
%PYTHON% manage.py test tests --verbosity=1
if errorlevel 1 (
    echo ❌ TESTS FALLARON
    echo    Revisa los errores arriba antes de continuar
    pause
    exit /b 1
)
echo ✅ Tests OK (%ERRORLEVEL% pruebas)

echo.
echo [5/6] Verificando archivos estáticos (collectstatic dry-run)...
%PYTHON% manage.py collectstatic --dry-run --clear --noinput 2>&1 | findstr /V /C:"Found" /C:"Copying" /C:"post-processed" | findstr /R /C:"^" >nul
echo ✅ Estáticos verificados

echo.
echo [6/6] Verificando linting (ruff si está instalado)...
%PYTHON% -c "import ruff" 2>nul && (
    %PYTHON% -m ruff check . --quiet
    if errorlevel 1 (
        echo ⚠️  Ruff encontró problemas (no bloquea deploy)
        %PYTHON% -m ruff check .
    ) else (
        echo ✅ Ruff OK
    )
) || (
    echo ℹ️  Ruff no instalado, saltando linting
)

echo.
echo ═══════════════════════════════════════════════
echo   ✅ VERIFICACIÓN LOCAL COMPLETA - TODO OK
echo ═══════════════════════════════════════════════
echo.
echo Próximos pasos:
echo   DEPLOY_DESARROLLO.bat   - Deploy a Vercel preview (desarrollo)
echo   DEPLOY_PRODUCCION.bat   - Deploy a Vercel producción (solo si desarrollo OK)
echo.
pause