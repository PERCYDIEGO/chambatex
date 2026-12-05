@echo off
REM ============================================
REM Script para sembrar datos de Armado en producción
REM ============================================

REM Activar entorno virtual
call .venv\Scripts\activate.bat

REM ============================================
REM CARGAR variables de .env.nube (producción)
REM ============================================
REM DATABASE_URL conecta a Supabase via pooler
set DATABASE_URL=postgresql://postgres:TaB7a2ZlpocW8-KiOPyEa7jiqYlcI_3u@aws-1-sa-east-1.pooler.supabase.com:6543/postgres?pgbouncer=true

REM SECRET_KEY - obtener de .env.produccion o definir manualmente
REM Si tienes un .env.local con SECRET_KEY, se usará ese
if exist .env.local (
    for /f "usebackq tokens=1,* delims==" %%a in (.env.local) do (
        if "%%a"=="SECRET_KEY" set "SECRET_KEY=%%b"
    )
)
if not defined SECRET_KEY echo WARNING: SECRET_KEY no está definido. El comando puede fallar.

set DEBUG=False
set ALLOWED_HOSTS=chambatex.pe,www.chambatex.pe

echo ============================================
echo Ejecutando sembrar_armado --borrar...
echo Database: %DATABASE_URL:~0,60%...
echo Secret Key: %SECRET_KEY:~0,10%...
echo.

python manage.py sembrar_armado --borrar

echo.
echo ============================================
echo SEMBRADOR COMPLETADO
echo ============================================
pause