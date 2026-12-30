$ErrorActionPreference = 'Stop'

$base = Split-Path -Parent $PSScriptRoot
$carpetaBot = Join-Path $base 'telegram_bot'
$archivoLatido = Join-Path $carpetaBot 'latido.json'
$archivoLog = Join-Path $carpetaBot 'vigilante.log'
$tareaBot = 'ChambaTex - Telegram'

function Leer-LatidoFresco {
    try {
        $latido = Get-Content -LiteralPath $archivoLatido -Raw | ConvertFrom-Json
        $fecha = [DateTimeOffset]::MinValue
        if (-not [DateTimeOffset]::TryParse([string]$latido.utc, [ref]$fecha)) {
            return
        }
        $edad = ([DateTimeOffset]::UtcNow - $fecha).TotalSeconds
        if ($edad -ge 0 -and $edad -lt 180) {
            return @{ Fecha = $fecha; Estado = $latido.estado; Proceso = $latido.pid }
        }
    } catch {
        # Un archivo ausente o ilegible se trata como falta de latido.
    }
}

function Escribir-Resultado($mensaje) {
    $linea = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $mensaje
    $log = Get-Item -LiteralPath $archivoLog -ErrorAction SilentlyContinue
    if ($log -and ($log.Length + $linea.Length + 2) -gt 200KB) {
        Move-Item -LiteralPath $archivoLog -Destination "$archivoLog.1" -Force
    }
    Add-Content -LiteralPath $archivoLog -Value $linea -Encoding ASCII
}

try {
    $tarea = Get-ScheduledTask -TaskName $tareaBot -TaskPath '\' -ErrorAction SilentlyContinue
    if (-not $tarea -or $tarea.State -eq 'Disabled' -or -not $tarea.Settings.Enabled) {
        & (Join-Path $carpetaBot 'instalar_inicio.ps1') | Out-Null
        Escribir-Resultado 'Tarea del bot registrada, habilitada e iniciada.'
        exit 0
    }

    # Un latido sin_red fresco tambien indica que el bot sigue activo.
    if ($tarea.State -eq 'Running' -and (Leer-LatidoFresco)) {
        exit 0
    }

    try {
        Stop-ScheduledTask -TaskName $tareaBot -TaskPath '\'
    } catch {
        if ((Get-ScheduledTask -TaskName $tareaBot -TaskPath '\').State -eq 'Running') {
            throw
        }
    }

    $rutaBot = Join-Path $carpetaBot 'bot.py'
    $patronBot = '(?:^|[\s"])' + [regex]::Escape($rutaBot) + '(?:[\s"]|$)'
    $procesos = Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'"
    foreach ($proceso in $procesos) {
        if ($proceso.CommandLine -match $patronBot) {
            Get-Process -Id $proceso.ProcessId -ErrorAction SilentlyContinue | Stop-Process -Force
        }
    }

    $arranque = [DateTimeOffset]::UtcNow
    Start-ScheduledTask -TaskName $tareaBot -TaskPath '\'
    $limite = $arranque.AddSeconds(45)
    while ([DateTimeOffset]::UtcNow -lt $limite) {
        $latido = Leer-LatidoFresco
        if ($latido -and $latido.Fecha -ge $arranque) {
            Escribir-Resultado ('Bot reiniciado. Latido recibido (estado {0}, PID {1}).' -f $latido.Estado, $latido.Proceso)
            exit 0
        }
        Start-Sleep -Seconds 1
    }

    Escribir-Resultado 'Bot iniciado sin latido nuevo en 45 segundos.'
    exit 1
} catch {
    Escribir-Resultado 'Error al recuperar la tarea del bot.'
    exit 1
}
