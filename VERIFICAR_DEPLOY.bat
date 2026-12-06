@echo off
REM ============================================
REM Verificación post-deploy de ChambaTex
REM Uso: VERIFICAR_DEPLOY.bat [desarrollo|produccion]
REM ============================================

setlocal enabledelayedexpansion

if "%~1"=="" (
    echo Uso: VERIFICAR_DEPLOY.bat [desarrollo|produccion]
    echo.
    echo desarrollo   - Verifica https://chambatex-dev.vercel.app
    echo produccion   - Verifica https://www.chambatex.pe
    pause
    exit /b 1
)

set AMBIENTE=%1

if "%AMBIENTE%"=="desarrollo" (
    set BASE_URL=https://chambatex-dev.vercel.app
) else if "%AMBIENTE%"=="produccion" (
    set BASE_URL=https://www.chambatex.pe
) else (
    echo ❌ Ambiente inválido: %AMBIENTE%
    echo Use: desarrollo o produccion
    pause
    exit /b 1
)

echo.
echo ═══════════════════════════════════════════════
echo   VERIFICACIÓN POST-DEPLOY: %AMBIENTE%
echo   URL base: %BASE_URL%
echo ═══════════════════════════════════════════════
echo.

REM Verificar curl
curl --version >nul 2>&1
if errorlevel 1 (
    echo ❌ ERROR: curl no encontrado
    echo    Instala curl o usa PowerShell Invoke-WebRequest
    pause
    exit /b 1
)

set EXIT_CODE=0

REM Función para verificar una URL
call :VERIFICAR_URL "%BASE_URL%/salud/" "Health check" || set EXIT_CODE=1
call :VERIFICAR_URL "%BASE_URL%/" "Portada" || set EXIT_CODE=1
call :VERIFICAR_URL "%BASE_URL%/avisos/" "Listado avisos" || set EXIT_CODE=1
call :VERIFICAR_URL "%BASE_URL%/cuenta/entrar/" "Login" || set EXIT_CODE=1
call :VERIFICAR_URL "%BASE_URL%/avisos/planes/" "Planes avisos" || set EXIT_CODE=1

if "%AMBIENTE%"=="produccion" (
    REM Cargar admin ruta para producción
    if exist .env.nube (
        for /f "usebackq tokens=1,* delims==" %%a in (.env.nube) do (
            if not "%%a"=="" if not "%%a"=="#*" if "%%a"=="PROD_ADMIN_RUTA" set "ADMIN_RUTA=%%b"
        )
    )
    if defined ADMIN_RUTA (
        call :VERIFICAR_URL "%BASE_URL%/%ADMIN_RUTA%/" "Panel admin" || set EXIT_CODE=1
    )
)

echo.
if %EXIT_CODE%==0 (
    echo ═══════════════════════════════════════════════
    echo   ✅ TODAS LAS VERIFICACIONES PASARON
    echo ════════════════════════════════════════════════
) else (
    echo ════════════════════════════════════════════════
    echo   ❌ ALGUNAS VERIFICACIONES FALLARON
    echo ════════════════════════════════════════════════
)

pause
exit /b %EXIT_CODE%

:VERIFICAR_URL
set URL=%~1
set DESCRIPCION=%~2

echo Verificando %DESCRIPCION%...
echo   %URL%

curl -s -o nul -w "%%{http_code}" --max-time 15 "%URL%" | findstr /R "^2[0-9][0-9]$" >nul
if errorlevel 1 (
    echo   ❌ FALLÓ (no 2xx)
    echo.
    exit /b 1
) else (
    echo   ✅ OK (2xx)
    echo.
    exit /b 0
)