@echo off
REM ============================================
REM Deploy a Vercel PRODUCCIÓN
REM SOLO ejecutar si DESARROLLO está verificado y OK
REM ============================================

setlocal enabledelayedexpansion

echo.
echo ═══════════════════════════════════════════════
echo   CHAMBATEX - DEPLOY PRODUCCIÓN (Vercel --prod)
echo ═══════════════════════════════════════════════
echo.
echo ⚠️  ADVERTENCIA: Esto publica a https://www.chambatex.pe
echo ⚠️  Solo continuar si DESARROLLO fue verificado y funciona
echo.

REM Confirmación interactiva
choice /C SN /M "¿Confirmas deploy a PRODUCCIÓN? (S/N): "
if errorlevel 2 (
    echo Cancelado.
    pause
    exit /b 0
)

echo.
echo [1/4] Verificando vercel CLI...
vercel --version >nul 2>&1
if errorlevel 1 (
    echo ❌ ERROR: vercel CLI no encontrado
    pause
    exit /b 1
)

echo [2/4] Cargando variables de PRODUCCIÓN desde .env.nube...
if not exist .env.nube (
    echo ❌ ERROR: No se encuentra .env.nube
    pause
    exit /b 1
)

for /f "usebackq tokens=1,* delims==" %%a in (.env.nube) do (
    if not "%%a"=="" if not "%%a"=="#*" set "%%a=%%b"
)

REM Variables requeridas para producción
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
if not defined PROD_DB_PASSWORD (
    echo ❌ ERROR: PROD_DB_PASSWORD no está en .env.nube
    pause
    exit /b 1
)
if not defined PROD_ADMIN_RUTA (
    echo ❌ ERROR: PROD_ADMIN_RUTA no está en .env.nube
    pause
    exit /b 1
)
if not defined PROD_REF (
    echo ❌ ERROR: PROD_REF no está en .env.nube
    pause
    exit /b 1
)
if not defined PROD_POOLER (
    echo ❌ ERROR: PROD_POOLER no está en .env.nube
    pause
    exit /b 1
)

echo ✅ Variables de producción cargadas

echo.
echo [3/4] Construyendo DATABASE_URL de producción (pooler transacción 6543)...
set DATABASE_URL=postgresql://postgres:%PROD_DB_PASSWORD%@%PROD_POOLER%:6543/postgres?pgbouncer=true

REM Leer SECRET_KEY de .env.produccion (el archivo real de producción)
if exist .env.produccion (
    for /f "usebackq tokens=1,* delims==" %%a in (.env.produccion) do (
        if not "%%a"=="" if not "%%a"=="#*" if "%%a"=="SECRET_KEY" set "SECRET_KEY=%%b"
    )
)
if not defined SECRET_KEY (
    echo ❌ ERROR: SECRET_KEY no encontrada en .env.produccion
    pause
    exit /b 1
)

echo [4/4] Deployando a Vercel PRODUCCIÓN (--prod)...
echo      Región: gru1 (São Paulo)
echo      Dominios: chambatex.pe, www.chambatex.pe, chambatex.vercel.app
echo.

vercel deploy --prod ^
    --token=%VERCEL_OIDC_TOKEN% ^
    --env=DATABASE_URL="%DATABASE_URL%" ^
    --env=SECRET_KEY="%SECRET_KEY%" ^
    --env=DEBUG=false ^
    --env=ALLOWED_HOSTS="chambatex.pe,www.chambatex.pe,chambatex.vercel.app" ^
    --env=CSRF_TRUSTED_ORIGINS="https://chambatex.pe,https://www.chambatex.pe,https://chambatex.vercel.app" ^
    --env=SUPABASE_URL="%SUPABASE_URL%" ^
    --env=SUPABASE_SERVICE_KEY="%SUPABASE_SERVICE_KEY%" ^
    --env=SUPABASE_ANON_KEY="%SUPABASE_ANON_KEY%" ^
    --env=SUPABASE_BUCKET_PREFIJO="" ^
    --env=DB_SCHEMA="" ^
    --env=ADMIN_RUTA="%PROD_ADMIN_RUTA%" ^
    --env=VAPID_PUBLICO="%VAPID_PUBLICO%" ^
    --env=VAPID_PRIVADO="%VAPID_PRIVADO%" ^
    --env=VAPID_CONTACTO="mailto:soporte@chambatex.pe" ^
    --env=MODO_PRUEBA=true ^
    --env=OTP_MOSTRAR_EN_PANTALLA=true ^
    --env=DOMINIOS_INDEXABLES="chambatex.pe,www.chambatex.pe" ^
    --env=DOMINIO_CANONICO="chambatex.pe" ^
    --env=TURNSTILE_HOSTS="chambatex.pe,www.chambatex.pe,chambatex.vercel.app" ^
    --env=PROXY_CONFIABLE=true ^
    --env=SECURE_SSL_REDIRECT=true ^
    --env=SESSION_COOKIE_SECURE=true ^
    --env=CSRF_COOKIE_SECURE=true ^
    --env=HUELLA_KEY="%HUELLA_KEY%"

if errorlevel 1 (
    echo.
    echo ❌ ERROR en deploy producción
    pause
    exit /b 1
)

echo.
echo ═══════════════════════════════════════════════
echo   ✅ DEPLOY PRODUCCIÓN COMPLETADO
echo ═══════════════════════════════════════════════
echo.
echo URLs de producción:
echo   https://www.chambatex.pe
echo   https://chambatex.pe
echo   https://chambatex.vercel.app
echo.
echo Verificación post-deploy:
echo   1. /salud/ → 200
echo   2. / → 200 (portada)
echo   3. /avisos/ → 200
echo   4. /cuenta/entrar/ → 200
echo   5. /avisos/planes/ → 200
echo   6. Panel admin: /%PROD_ADMIN_RUTA/ → 200
echo.
echo Si algo falla: revisa logs en Vercel dashboard
echo.
pause