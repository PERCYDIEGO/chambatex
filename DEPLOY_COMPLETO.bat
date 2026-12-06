@echo off
REM ============================================
REM Deploy COMPLETO ChambaTex: Local -> Desarrollo -> Producción
REM Orquesta todo el flujo con verificaciones en cada paso
REM ============================================

setlocal enabledelayedexpansion

echo.
echo ═══════════════════════════════════════════════
echo   CHAMBATEX - DEPLOY COMPLETO (LOCAL -> DEV -> PROD)
echo ═══════════════════════════════════════════════
echo.
echo Este script ejecuta el flujo completo:
echo   1. DEPLOY_LOCAL.bat       - Verificación local completa
echo   2. DEPLOY_DESARROLLO.bat  - Deploy a Vercel preview
echo   3. VERIFICAR_DEPLOY.bat   - Verifica desarrollo
echo   4. DEPLOY_PRODUCCION.bat  - Deploy a producción (con confirmación)
echo   5. VERIFICAR_DEPLOY.bat   - Verifica producción
echo.
echo Puedes cancelar en cualquier paso (Ctrl+C o respuesta N).
echo.

REM Paso 1: Verificación local
echo ═══════════════════════════════════════════════
echo PASO 1/5: VERIFICACIÓN LOCAL
echo ═══════════════════════════════════════════════
call DEPLOY_LOCAL.bat
if errorlevel 1 (
    echo.
    echo ❌ VERIFICACIÓN LOCAL FALLÓ - Deploy abortado
    pause
    exit /b 1
)

REM Paso 2: Deploy desarrollo
echo.
echo ═══════════════════════════════════════════════
echo PASO 2/5: DEPLOY DESARROLLO
echo ═══════════════════════════════════════════════
choice /C SN /M "¿Continuar con deploy a DESARROLLO? (S/N): "
if errorlevel 2 (
    echo Cancelado en paso 2.
    pause
    exit /b 0
)

call DEPLOY_DESARROLLO.bat
if errorlevel 1 (
    echo.
    echo ❌ DEPLOY DESARROLLO FALLÓ - Deploy abortado
    pause
    exit /b 1
)

REM Paso 3: Verificar desarrollo
echo.
echo ═══════════════════════════════════════════════
echo PASO 3/5: VERIFICAR DESARROLLO
echo ═══════════════════════════════════════════════
echo Esperando 15 segundos para que Vercel propague el deploy...
timeout /t 15 /nobreak >nul

call VERIFICAR_DEPLOY.bat desarrollo
if errorlevel 1 (
    echo.
    echo ❌ VERIFICACIÓN DESARROLLO FALLÓ
    echo    Revisa https://chambatex-dev.vercel.app y logs en Vercel
    choice /C SN /M "¿Forzar deploy a producción de todos modos? (S/N): "
    if errorlevel 2 (
        echo Deploy abortado.
        pause
        exit /b 1
    )
    echo ⚠️  Continuando a producción BAJO TU RESPONSABILIDAD...
) else (
    echo.
    echo ✅ Desarrollo verificado OK
)

REM Paso 4: Deploy producción
echo.
echo ═══════════════════════════════════════════════
echo PASO 4/5: DEPLOY PRODUCCIÓN
echo ═══════════════════════════════════════════════
choice /C SN /M "¿Continuar con deploy a PRODUCCIÓN? (S/N): "
if errorlevel 2 (
    echo Cancelado en paso 4. Desarrollo queda en: https://chambatex-dev.vercel.app
    pause
    exit /b 0
)

call DEPLOY_PRODUCCION.bat
if errorlevel 1 (
    echo.
    echo ❌ DEPLOY PRODUCCIÓN FALLÓ
    pause
    exit /b 1
)

REM Paso 5: Verificar producción
echo.
echo ═══════════════════════════════════════════════
echo PASO 5/5: VERIFICAR PRODUCCIÓN
echo ═══════════════════════════════════════════════
echo Esperando 20 segundos para que Vercel propague el deploy...
timeout /t 20 /nobreak >nul

call VERIFICAR_DEPLOY.bat produccion
if errorlevel 1 (
    echo.
    echo ❌ VERIFICACIÓN PRODUCCIÓN FALLÓ
    echo    Revisa https://www.chambatex.pe y logs en Vercel
    pause
    exit /b 1
)

echo.
echo ═══════════════════════════════════════════════
echo   🎉 DEPLOY COMPLETO EXITOSO
echo ═══════════════════════════════════════════════
echo.
echo Producción: https://www.chambatex.pe
echo Desarrollo: https://chambatex-dev.vercel.app
echo.
pause