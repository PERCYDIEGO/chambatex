@echo off
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
REM Claude 07-12-2026 (regla de Percy "un servicio = un proceso"): antes de abrir ChambaTex se cierran los servidores
REM viejos de :8100 (runserver duplicados y cualquier "python -m http.server 8100"). El 07-12 habia 5 a la vez y cada
REM visita caia en uno distinto: los cambios "no se veian" y salia "File not found".
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ids = @(Get-NetTCPConnection -LocalPort 8100 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess) + @(Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | Where-Object { $_.CommandLine -match 'runserver\s+(\S+:)?8100' -or $_.CommandLine -match 'http\.server\s+8100' } | Select-Object -ExpandProperty ProcessId); $ids | Where-Object { $_ -gt 4 } | Sort-Object -Unique | ForEach-Object { Write-Host ('Cerrando servidor viejo PID ' + $_); Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
.venv\Scripts\python.exe manage.py migrate --noinput
start "" http://127.0.0.1:8100
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8100
