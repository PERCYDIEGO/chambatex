@echo off
REM ============================================
REM Script para sembrar datos de Armado en producción
REM ============================================

REM Activar entorno virtual
call .venv\Scripts\activate.bat

REM ============================================
REM CARGAR variables de .env.produccion si existe
REM ============================================
if exist .env.produccion (
    for /f "usebackq tokens=1,* delims==" %%a in (.env.produccion) do (
        set "%%a=%%b"
    )
)

REM Variables de producción (editar .env.produccion si cambian)
if not defined DATABASE_URL set DATABASE_URL=postgresql://postgres:TaB7a2ZlpocW8-KiOPyEa7jiqYlcI_3u@aws-1-sa-east-1.pooler.supabase.com:6543/postgres?pgbouncer=true
if not defined SECRET_KEY set SECRET_KEY=TU_SECRET_KEY_DE_PRODUCCION_AQUI

set DEBUG=False
set ALLOWED_HOSTS=chambatex.pe,www.chambatex.pe

echo Ejecutando sembrar_armado --borrar...
echo Database: %DATABASE_URL%
echo Secret Key: %SECRET_KEY:~0,10%...
echo.

python manage.py sembrar_armado --borrar

echo.
echo ============================================
REM Pausar para ver resultados
pause