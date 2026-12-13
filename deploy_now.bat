@echo off
cd /d "%~dp0"
set "AGENTE=claude"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verificar_predeploy.ps1 -Aplicar -Desplegar -IncluirSinCommit
pause
