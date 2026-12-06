@echo off
REM ============================================
REM Script para sembrar datos de Armado en producción (solo siembra)
REM ============================================

REM Cargar .env.produccion si existe
if exist .env.produccion (
    echo Cargando .env.produccion...
    for /f "usebackq tokens=1,* delims==" %%a in (.env.produccion) do (
        if not "%%a"=="" if not "%%a"=="#*" set "%%a=%%b"
    )
) else (
    echo ERROR: No se encuentra .env.produccion
    pause
    exit /b 1
)

REM Verificar DATABASE_URL
if not defined DATABASE_URL (
    echo ERROR: DATABASE_URL no está definido en .env.produccion
    pause
    exit /b 1
)

REM Verificar SECRET_KEY
if not defined SECRET_KEY (
    echo WARNING: SECRET_KEY no está definido en .env.produccion
)

REM Activar entorno virtual
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else (
    echo WARNING: No se encontró .venv, usando python del sistema
)

echo ============================================
echo Ejecutando sembrar_armado --borrar...
echo Database: %DATABASE_URL:~0,60%...
echo.

python manage.py sembrar_armado --borrar

echo.
echo ============================================
echo SEMBRADOR COMPLETADO
echo ============================================
pause