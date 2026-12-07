@echo off
REM ============================================================================
REM ChambaTex - deploy a PRODUCCION (www.chambatex.pe)
REM Claude 06-12-2026 (Percy: "corrige todo para que no ocurra y los deploys se lancen bien"):
REM  - Ya no llama a "vercel" suelto (no esta en el PATH) ni pasa --env/--token: las variables de produccion
REM    viven en el panel de Vercel (MODO_PRUEBA, SECRET_KEY, DATABASE_URL...).
REM  - Delega en el UNICO camino oficial: scripts\verificar_predeploy.ps1 -Desplegar, que toma el candado
REM    (.agentes\deploy.lock), exige arbol limpio (solo sube HEAD), revisa logo e iconos, corre checks,
REM    despliega con npx vercel@latest y anota en .agentes\deploys.log.
REM Respaldo de la version anterior: DEPLOY_PRODUCCION.bat.bak.20261206
REM ============================================================================
setlocal
cd /d "%~dp0"

echo.
echo   CHAMBATEX - DEPLOY PRODUCCION (www.chambatex.pe)
echo   Se sube exactamente el ultimo commit (HEAD). Cambios sin commit = no se despliega.
echo.

if "%AGENTE%"=="" set "AGENTE=%USERNAME%"

choice /C SN /M "Confirmas deploy a PRODUCCION"
if errorlevel 2 (
    echo Cancelado.
    exit /b 0
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\verificar_predeploy.ps1" -Desplegar
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo ERROR: el deploy NO se hizo o fallo ^(codigo %RC%^). Lee el mensaje de arriba.
    exit /b %RC%
)
echo.
echo DEPLOY OK. Quedo anotado en .agentes\deploys.log
exit /b 0
