@echo off
setlocal
cd /d "%~dp0"

echo.
echo [1/3] Deteniendo la tarea programada...
schtasks /End /TN "ChambaTex - Telegram" >nul 2>&1

echo [2/3] Cerrando el bot si conserva el puerto 47831...
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference = 'Stop'; $ruta = Join-Path (Get-Location).Path 'bot.py'; $patron = '(?:^|[\s\x22])' + [regex]::Escape($ruta) + '(?:[\s\x22]|$)'; $conexion = Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -eq 47831 -and $_.LocalAddress -eq '127.0.0.1' }; if ($conexion) { $proceso = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $conexion.OwningProcess); if ($proceso) { if ($proceso.Name -notin @('python.exe', 'pythonw.exe') -or $proceso.CommandLine -notmatch $patron) { Write-Host 'El puerto pertenece a otro proceso.'; exit 1 }; Stop-Process -Id $proceso.ProcessId -Force } }"
if errorlevel 1 (
    echo No se pudo cerrar el bot de forma segura.
    exit /b 1
)

echo [3/3] Arrancando el bot y esperando un latido nuevo...
powershell.exe -NoProfile -NonInteractive -Command "$arranque = [DateTimeOffset]::UtcNow; schtasks.exe /Run /TN 'ChambaTex - Telegram' | Out-Null; if ($LASTEXITCODE -ne 0) { exit 1 }; $limite = $arranque.AddSeconds(45); while ([DateTimeOffset]::UtcNow -lt $limite) { try { $latido = Get-Content -LiteralPath 'latido.json' -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop; $fecha = [DateTimeOffset]::MinValue; if ([DateTimeOffset]::TryParse([string]$latido.utc, [ref]$fecha) -and $fecha -ge $arranque -and $fecha -le [DateTimeOffset]::UtcNow) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
    echo No se confirmo un latido nuevo del bot.
    exit /b 1
)

echo Bot iniciado. Latido nuevo confirmado.
exit /b 0
