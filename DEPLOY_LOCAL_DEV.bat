@echo off
REM ============================================
REM Verificación LOCAL con base de datos DESARROLLO (Supabase dev)
REM Útil para probar migraciones y código contra DB real antes de deploy
REM ============================================

setlocal enabledelayedexpansion

echo.
echo ═══════════════════════════════════════════════
echo   VERIFICACIÓN LOCAL CON DB DESARROLLO (Supabase dev)
echo ═══════════════════════════════════════════════
echo.

REM Verificar .env.nube
if not exist .env.nube (
    echo ❌ ERROR: No se encuentra .env.nube
    pause
    exit /b 1
)

REM Cargar variables de desarrollo
for /f "usebackq tokens=1,* delims==" %%a in (.env.nube) do (
    if not "%%a"=="" if not "%%a"=="#*" set "%%a=%%b"
)

if not defined DEV_DB_PASSWORD (
    echo ❌ ERROR: DEV_DB_PASSWORD no está en .env.nube
    pause
    exit /b 1
)
if not defined PROD_POOLER (
    echo ❌ ERROR: PROD_POOLER no está en .env.nube
    pause
    exit /b 1
)
if not defined SUPABASE_URL (
    echo ❌ ERROR: SUPABASE_URL no está en .env.nube
    pause
    exit /b 1
)
if not defined SUPABASE_SERVICE_KEY (
    echo ❌ ERROR: SUPABASE_SERVICE_KEY no está en .env.nube
    pause
    exit /b 1
)
if not defined SUPABASE_ANON_KEY (
    echo ❌ ERROR: SUPABASE_ANON_KEY no está en .env.nube
    pause
    exit /b 1
)
if not defined DEV_ADMIN_RUTA (
    echo ❌ ERROR: DEV_ADMIN_RUTA no está en .env.nube
    pause
    exit /b 1
)

set DATABASE_URL=postgresql://postgres:%DEV_DB_PASSWORD%@%PROD_POOLER%:5432/postgres?pgbouncer=true&options=-c%%20search_path%%3Ddev
set SECRET_KEY=clave-desarrollo-local-temporal
set DEBUG=false
set ALLOWED_HOSTS=localhost,127.0.0.1,testserver
set CSRF_TRUSTED_ORIGINS=http://localhost,http://127.0.0.1
set SUPABASE_BUCKET_PREFIJO=dev-
set DB_SCHEMA=dev
set ADMIN_RUTA=%DEV_ADMIN_RUTA%
set VAPID_PUBLICO=%VAPID_PUBLICO%
set VAPID_PRIVADO=%VAPID_PRIVADO%
set MODO_PRUEBA=true
set OTP_MOSTRAR_EN_PANTALLA=true
set PROXY_CONFIABLE=true

echo ✅ Variables de desarrollo cargadas
echo    DB: postgresql://postgres:***@%PROD_POOLER%:5432/postgres?search_path=dev
echo    Supabase: %SUPABASE_URL%
echo.

if not exist .venv\Scripts\python.exe (
    echo ❌ ERROR: No se encuentra .venv\Scripts\python.exe
    pause
    exit /b 1
)

set PYTHON=.venv\Scripts\python.exe

echo [1/5] Instalando/actualizando dependencias...
%PYTHON% -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ❌ ERROR instalando dependencias
    pause
    exit /b 1
)
echo ✅ Dependencias OK

echo.
echo [2/5] Verificando migraciones...
%PYTHON% manage.py makemigrations --check --dry-run
if errorlevel 1 (
    echo ❌ ERROR: Hay migraciones pendientes
    echo    Ejecuta: %PYTHON% manage.py makemigrations
    pause
    exit /b 1
)
echo ✅ Sin migraciones pendientes

echo.
echo [3/5] Aplicando migraciones a DB desarrollo...
%PYTHON% manage.py migrate --noinput
if errorlevel 1 (
    echo ❌ ERROR aplicando migraciones
    pause
    exit /b 1
)
echo ✅ Migraciones aplicadas

echo.
echo [4/5] Check configuración producción...
%PYTHON% manage.py check --deploy --fail-level ERROR
if errorlevel 1 (
    echo ❌ ERROR en check --deploy
    pause
    exit /b 1
)
echo ✅ Check deploy OK

echo.
echo [5/5] Ejecutando tests...
%PYTHON% manage.py test tests --verbosity=1
if errorlevel 1 (
    echo ❌ TESTS FALLARON
    pause
    exit /b 1
)
echo ✅ Tests OK

echo.
echo ═══════════════════════════════════════════════
echo   ✅ VERIFICACIÓN LOCAL CON DB DEV COMPLETA
echo ═══════════════════════════════════════════════
echo.
echo La base de datos de desarrollo está lista.
echo Puedes probar el servidor local:
echo    %PYTHON% manage.py runserver 127.0.0.1:8100
echo.
pause