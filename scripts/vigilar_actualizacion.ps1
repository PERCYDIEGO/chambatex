# Percy 24-11-2026: la tarea «ChambaTex - actualizar leads» corre esto cada 5 minutos (antes 10; 01-12-2026)
# (se crea con scripts\registrar_tarea_actualizar.ps1).
# 1) Avisa a la web que la PC está prendida y pregunta si toca actualizar (botón del admin / Telegram, o pasó la frecuencia elegida en Telegram ⏱️ o en el admin: 15 min a 1 día).
# 2) Si toca, corre sincronizar_hipertex.ps1 (buscador de Hipertex → PC → web), con 45 min como máximo,
#    y anota el resultado en el admin.
# Solo LEE la Central de Hipertex: no la reinicia ni toca sus archivos.
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "conexion_nube.ps1")
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new() } catch { }   # Python escribe UTF-8; sin esto: «d├¡as»
$telegramEnv = Join-Path $raiz "telegram_bot\.env"
if (Test-Path $telegramEnv) {
    $telegram = @{}
    Get-Content $telegramEnv -Encoding UTF8 | Where-Object { $_ -match "^TELEGRAM_TOKEN=|^OWNER_ID=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $telegram[$k] = $v.Trim().Trim('"').Trim("'") }
    if ($telegram.TELEGRAM_TOKEN) { $env:TELEGRAM_TOKEN = $telegram.TELEGRAM_TOKEN }
    if ($telegram.OWNER_ID) { $env:TELEGRAM_CHAT_ID = $telegram.OWNER_ID }
}
$py = Join-Path $raiz ".venv\Scripts\python.exe"
$nube = Join-Path $raiz ".env.nube"
$logSync = Join-Path $raiz "datos\sincronizar.log"
$logVig = Join-Path $raiz "datos\vigilar.log"
$MAX_MINUTOS = 45

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $logVig -Encoding utf8 }

function Con-Nube([scriptblock]$bloque) {
    $env:DATABASE_URL = Url-Nube (Leer-Nube $nube)
    $env:PYTHONUTF8 = "1"
    try { & $bloque } finally { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue }
}

if (-not (Test-Path $nube)) { Anotar "Sin .env.nube: no hay a dónde subir"; exit 0 }
Set-Location $raiz

$id = $null
Con-Nube {
    $salidaTurno = & $py manage.py actualizacion turno 2>&1
    $script:codigo = $LASTEXITCODE
    $script:id = $salidaTurno | Where-Object { "$_" -match '^\d+$' } | Select-Object -Last 1
}
if ($codigo -eq 3) { exit 0 }            # no toca: solo se marcó el latido
if ($codigo -ne 0 -or -not ("$id" -match '^\d+$')) { Anotar "ERROR turno | codigo $codigo; sin ID valido"; exit 1 }

Anotar "Actualización #${id}: empieza"
$env:CHAMBATEX_ACTUALIZACION_ID = $id
# Aviso temprano: si faltan migraciones en la nube, la carga solo actualizara la PC (26-11-2026)
Con-Nube {
    $null = & $py manage.py migrate --check --skip-checks 2>&1
    if ($LASTEXITCODE -ne 0) {
        $null = & $py manage.py actualizacion avisar --texto "Aviso ChambaTex: faltan migraciones en la web. La carga #$id actualizara la PC pero NO subira a la web." 2>&1
    }
}
$antes = if (Test-Path $logSync) { (Get-Content $logSync -Encoding UTF8).Count } else { 0 }
$estado = "error"
try {
    $proc = Start-Process powershell.exe -PassThru -WindowStyle Hidden -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$(Join-Path $PSScriptRoot 'sincronizar_hipertex.ps1')`"")
    # 25-11-2026: sin leer Handle antes de esperar, PowerShell 5.1 deja ExitCode vacío y TODA corrida
    # quedaba «Con error» (nunca 100 %) aunque terminara bien. Probado: sin Handle → vacío; con Handle → 0.
    $null = $proc.Handle
    if ($proc.WaitForExit($MAX_MINUTOS * 60 * 1000)) {
        if ($proc.ExitCode -eq 0) { $estado = "ok" }
    }
    else {
        # colgada (Supabase lento, disco D desconectado…): se corta para que la PC siga respondiendo
        & taskkill.exe /PID $proc.Id /T /F | Out-Null
        "$(Get-Date -Format 'yyyy-MM-dd HH:mm') ERROR | pasaron $MAX_MINUTOS min sin terminar: se cortó" | Add-Content -Path $logSync -Encoding utf8
    }
}
finally {
    $tmp = Join-Path $env:TEMP "chambatex_actualizacion_$id.txt"
    $lineasVuelta = @(if (Test-Path $logSync) { Get-Content $logSync -Encoding UTF8 | Select-Object -Skip $antes })
    if (-not ($lineasVuelta -match ' OK nube \|')) { $estado = "error" }
    $lineasVuelta -join "`n" | Set-Content -LiteralPath $tmp -Encoding UTF8
    $res = ""
    foreach ($intento in 1..3) {   # un corte de red no debe dejar la fila «Actualizando…»
        Con-Nube {
            $salidaTermino = & $py manage.py actualizacion terminar --id $id --estado $estado --archivo $tmp --resultado 2>&1
            $script:codTerm = $LASTEXITCODE
            $confirmacion = $salidaTermino | Where-Object { "$_" -match '^ESTADO\|(ok|error)$' } | Select-Object -Last 1
            if ($script:codTerm -eq 0 -and $confirmacion) {
                $script:estado = "$confirmacion".Split('|')[1]
                $script:res = $salidaTermino | Where-Object { $_ -is [string] -and $_ -notlike 'ESTADO|*' } | Select-Object -Last 1
            } elseif ($script:codTerm -eq 0) {
                $script:codTerm = 1
            }
        }
        if ($codTerm -eq 0) { break }
        Start-Sleep -Seconds 30
    }
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    Remove-Item Env:CHAMBATEX_ACTUALIZACION_ID -ErrorAction SilentlyContinue
    if ($codTerm -eq 0) { Anotar "Actualización #${id}: $estado | $res" }
    else { Anotar "Actualización #${id}: terminó ($estado) pero NO se pudo anotar en la web | $res" }
}
if ($codTerm -ne 0 -or $estado -ne "ok") { exit 1 }
