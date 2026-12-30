# Percy 24-11-2026: la tarea «ChambaTex - actualizar leads» corre esto cada 5 minutos (antes 10; 01-12-2026)
# (se crea con scripts\registrar_tarea_actualizar.ps1).
# 1) Avisa a la web que la PC está prendida y pregunta si toca actualizar (botón del admin / Telegram, o pasó la frecuencia elegida en Telegram ⏱️ o en el admin: 15 min a 1 día).
# 2) Si toca, corre sincronizar_leads.ps1 (buscador de Hipertex → PC → web), con 45 min como máximo,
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
    $cfg = Leer-Nube $nube
    $env:DATABASE_URL = Url-Nube $cfg
    # fotos del buzón al Storage de la web (24-12-2026): sin esto quedarían solo en la PC
    $env:SUPABASE_URL = $cfg.PROD_SUPABASE_URL
    $env:SUPABASE_SERVICE_KEY = $cfg.PROD_SUPABASE_SERVICE_KEY
    $env:PYTHONUTF8 = "1"
    try { & $bloque } finally { Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY -ErrorAction SilentlyContinue }
}

if (-not (Test-Path $nube)) { Anotar "Sin .env.nube: no hay a dónde subir"; exit 0 }
Set-Location $raiz

$id = $null
Con-Nube { $script:id = (& $py manage.py actualizacion turno 2>&1 | Select-Object -Last 1); $script:codigo = $LASTEXITCODE }
if ($codigo -eq 3) { exit 0 }            # no toca: solo se marcó el latido
if ($codigo -ne 0 -or -not ("$id" -match '^\d+$')) { Anotar "ERROR turno | $id"; exit 1 }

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
    # 25-11-2026: ejecutar sincronizar_leads dentro de Con-Nube para que herede DATABASE_URL y SUPABASE_*
    # y las fichas se suban a Supabase (web), no solo a SQLite local.
    Con-Nube {
        $proc = Start-Process powershell.exe -PassThru -NoNewWindow -ArgumentList @(
            "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$(Join-Path $PSScriptRoot '..\..\monitor-scraping\scripts\sincronizar_leads.ps1')`"")
        # 25-11-2026: sin leer Handle antes de esperar, PowerShell 5.1 deja ExitCode vacío y TODA corrida
        # quedaba «Con error» (nunca 100 %) aunque terminara bien. Probado: sin Handle → vacío; con Handle → 0.
        $null = $proc.Handle
        if ($proc.WaitForExit($MAX_MINUTOS * 60 * 1000)) {
            if ($proc.ExitCode -eq 0) { $script:estado = "ok" }
        }
        else {
            # colgada (Supabase lento, disco D desconectado…): se corta para que la PC siga respondiendo
            & taskkill.exe /PID $proc.Id /T /F | Out-Null
            "$(Get-Date -Format 'yyyy-MM-dd HH:mm') ERROR | pasaron $MAX_MINUTOS min sin terminar: se cortó" | Add-Content -Path $logSync -Encoding utf8
        }
    }
}
catch {
    Anotar "ERROR sincronizar | $_"
    $estado = "error"
}
finally {
    $tmp = Join-Path $env:TEMP "chambatex_actualizacion_$id.txt"
    if (Test-Path $logSync) { Get-Content $logSync -Encoding UTF8 | Select-Object -Skip $antes | Set-Content -Path $tmp -Encoding utf8 } else { "" | Set-Content $tmp }
    $res = ""
    foreach ($intento in 1..3) {   # un corte de red no debe dejar la fila «Actualizando…»
        Con-Nube { $script:res = (& $py manage.py actualizacion terminar --id $id --estado $estado --archivo $tmp 2>&1 | Select-Object -Last 1); $script:codTerm = $LASTEXITCODE }
        if ("$res" -match '^RESULTADO_ERROR:') { $estado = 'error' }
        if ($codTerm -eq 0) { break }
        Start-Sleep -Seconds 30
    }
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    Remove-Item Env:CHAMBATEX_ACTUALIZACION_ID -ErrorAction SilentlyContinue
    if ($codTerm -eq 0) { Anotar "Actualización #${id}: $estado | $res" }
    else { Anotar "Actualización #${id}: terminó ($estado) pero NO se pudo anotar en la web | $res" }
}
if ($estado -ne 'ok' -or $codTerm -ne 0) { exit 1 }
