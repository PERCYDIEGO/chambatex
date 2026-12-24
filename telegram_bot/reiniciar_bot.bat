@echo off
cd /d "%~dp0"

echo.
echo ============================================================
echo Reiniciando bot ChambaTex @Chambatex_percy_bot
echo ============================================================
echo.

echo [1/3] Deteniendo la tarea programada...
schtasks /End /TN "ChambaTex - Telegram" >nul 2>&1
echo      Hecho.

echo [2/3] Cerrando procesos bot.py antiguos...
tasklist /FI "IMAGENAME eq python.exe" >nul
for /f "tokens=2" %%a in ('tasklist /FI "IMAGENAME eq python.exe" ^| findstr /I "python.exe"') do (
    taskkill /PID %%a /F >nul
)
echo      Hecho.

echo [3/3] Arrancando el bot...
schtasks /Run /TN "ChambaTex - Telegram" >nul
timeout /t 10 /nobreak >nul

echo.
echo ============================================================
echo Verificando que el bot arrancó...
timeout /t 12 /nobreak >nul

echo.
echo ============================================================
echo Comprueba que el bot está activo:
echo 1. Abre Telegram y envía /start a @Chambatex_percy_bot
echo 2. O revisa el log:
echo     type "bot.log" | find /i "iniciado"
echo.
echo ============================================================
pause