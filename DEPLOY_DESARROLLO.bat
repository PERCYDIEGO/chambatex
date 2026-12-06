@echo off
REM ============================================
REM Deploy a Vercel DESARROLLO (preview)
REM Requiere: vercel CLI instalado (npm i -g vercel)
REM y haber corrido DEPLOY_LOCAL.bat antes
REM ============================================

setlocal enabledelayedexpansion

echo.
echo ═══════════════════════════════════════════════
echo   CHAMBATEX - DEPLOY DESARROLLO (Vercel Preview)
echo ═══════════════════════════════════════════════
echo.

REM Verificar vercel CLI
vercel --version >nul 2>&1
if errorlevel 1 (
    echo ❌ ERROR: vercel CLI no encontrado
    echo    Instala: npm install -g vercel
    pause
    exit /b 1
)

REM Verificar .env.nube existe (tiene claves de desarrollo)
if not exist .env.nube (
    echo ❌ ERROR: No se encuentra .env.nube
    echo    Necesitas las claves de desarrollo (Supabase dev, VAPID, etc.)
    pause
    exit /b 1
)

echo [1/4] Cargando variables de DESARROLLO desde .env.nube...
echo      (DB_SCHEMA=dev, pooler sesión 5432, bucket prefijo dev-)
echo.

REM Leer .env.nube y setear variables para vercel
for /f "usebackq tokens=1,* delims==" %%a in (.env.nube) do (
    if not "%%a"=="" if not "%%a"=="#*" set "%%a=%%b"
)

REM Variables requeridas para desarrollo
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
if not defined DEV_DB_PASSWORD (
    echo ❌ ERROR: DEV_DB_PASSWORD no está en .env.nube
    pause
    exit /b 1
)
if not defined DEV_ADMIN_RUTA (
    echo ❌ ERROR: DEV_ADMIN_RUTA no está en .env.nube
    pause
    exit /b 1
)

echo ✅ Variables de desarrollo cargadas

echo.
echo [2/4] Construyendo DATABASE_URL de desarrollo (pooler sesión 5432)...
set DATABASE_URL=postgresql://postgres:%DEV_DB_PASSWORD%@%PROD_POOLER%:5432/postgres?pgbouncer=true&options=-c%%20search_path%%3Ddev

echo [3/4] Deployando a Vercel PREVIEW...
echo      (usa vercel.json + api/index.py, región gru1 São Paulo)
echo.

REM Deploy preview (no --prod)
vercel deploy ^
    --token=%VERCEL_OIDC_TOKEN% ^
    --env=DATABASE_URL="%DATABASE_URL%" ^
    --env=SECRET_KEY="clave-desarrollo-temporal-cambiar-en-produccion" ^
    --env=DEBUG=false ^
    --env=ALLOWED_HOSTS="chambatex-dev.vercel.app,localhost,127.0.0.1" ^
    --env=CSRF_TRUSTED_ORIGINS="https://chambatex-dev.vercel.app" ^
    --env=SUPABASE_URL="%SUPABASE_URL%" ^
    --env=SUPABASE_SERVICE_KEY="%SUPABASE_SERVICE_KEY%" ^
    --env=SUPABASE_ANON_KEY="%SUPABASE_ANON_KEY%" ^
    --env=SUPABASE_BUCKET_PREFIJO="dev-" ^
    --env=DB_SCHEMA="dev" ^
    --env=ADMIN_RUTA="%DEV_ADMIN_RUTA%" ^
    --env=VAPID_PUBLICO="%VAPID_PUBLICO%" ^
    --env=VAPID_PRIVADO="%VAPID_PRIVADO%" ^
    --env=VAPID_CONTACTO="mailto:soporte@chambatex.pe" ^
    --env=MODO_PRUEBA=true ^
    --env=OTP_MOSTRAR_EN_PANTALLA=true ^
    --env=DOMINIOS_INDEXABLES="" ^
    --env=DOMINIO_CANONICO="" ^
    --env=TURNSTILE_HOSTS="chambatex-dev.vercel.app" ^
    --env=PROXY_CONFIABLE=true ^
    --env=SECURE_SSL_REDIRECT=true ^
    --env=SESSION_COOKIE_SECURE=true ^
    --env=CSRF_COOKIE_SECURE=true

if errorlevel 1 (
    echo.
    echo ❌ ERROR en deploy desarrollo
    pause
    exit /b 1
)

echo.
echo [4/4] Configurando alias fijo para desarrollo...
vercel alias set chambatex-dev.vercel.app --token=%VERCEL_OIDC_TOKEN%

echo.
echo ═══════════════════════════════════════════════
echo   ✅ DEPLOY DESARROLLO COMPLETADO
echo ═══════════════════════════════════════════════
echo.
echo URL desarrollo: https://chambatex-dev.vercel.app
echo (privada: pide login Vercel)
echo.
echo Próximos pasos:
echo   1. Verifica en navegador: https://chambatex-dev.vercel.app
echo   2. Prueba: /salud/, /, /avisos/, /cuenta/entrar/, /avisos/planes/
echo   3. Si TODO OK: DEPLOY_PRODUCCION.bat
echo   4. Si hay problemas: revisa logs en Vercel dashboard
echo.
pause