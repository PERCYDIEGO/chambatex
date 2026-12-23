# Percy 26-11-2026: guardia de deploy. Nunca publicar con migraciones pendientes.
#   powershell -ExecutionPolicy Bypass -File scripts\verificar_predeploy.ps1                  → solo verifica
#   ... -File scripts\verificar_predeploy.ps1 -Aplicar                                        → respalda y migra
#   ... -File scripts\verificar_predeploy.ps1 -Aplicar -Desplegar                             → migra y publica
# El respaldo queda en %TEMP%\chambatex_predeploy_AAAAmmddHHmmss\. No toca publicidad/ ni servidores.
# 06-12-2026: ÚNICA vía de deploy a producción (DEPLOY_PRODUCCION.bat llama aquí). Toma .agentes/deploy.lock,
# exige árbol limpio (sube exactamente HEAD), revisa logo e iconos y anota en .agentes/deploys.log.
#   ... -Desplegar -IncluirSinCommit  → sube también cambios sin commit (solo con OK de Percy)
#   Pon $env:AGENTE = "claude" / "hermes" / "opencode" antes de correrlo para que quede quién desplegó.
param(
    [switch]$Aplicar,
    [switch]$Desplegar,
    [switch]$IncluirSinCommit,
    [string]$RutaNube
)

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raiz
$py = Join-Path $raiz ".venv\Scripts\python.exe"
$nube = if ($RutaNube) { $RutaNube } else { Join-Path $raiz ".env.nube" }
$sufijo = Get-Date -Format "yyyyMMddHHmmss"
$respaldos = Join-Path $env:TEMP "chambatex_predeploy_$sufijo"
New-Item -ItemType Directory -Path $respaldos -Force | Out-Null

function Info($texto) { Write-Host $texto }
function Fallar($texto) { throw $texto }

if (-not (Test-Path -LiteralPath $py)) { Fallar "Falta $py" }
if (-not (Test-Path -LiteralPath $nube)) { Fallar "Falta $nube" }

$cfg = @{}
Get-Content -LiteralPath $nube | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object {
    $k, $v = $_ -split "=", 2
    $cfg[$k] = $v.Trim()
}
$urlNube = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"

function Restaurar([string]$nombre, $valor) {
    if ($null -eq $valor) { Remove-Item "Env:$nombre" -ErrorAction SilentlyContinue }
    else { Set-Item "Env:$nombre" $valor }
}

function Ejecutar([bool]$usaNube, [string]$esquema, [string[]]$argumentos) {
    $antesUrl = $env:DATABASE_URL
    $antesEsquema = $env:DB_SCHEMA
    $antesPy = $env:PYTHONUTF8
    Remove-Item Env:DATABASE_URL, Env:DB_SCHEMA -ErrorAction SilentlyContinue
    $env:PYTHONUTF8 = "1"
    if ($usaNube) {
        $env:DATABASE_URL = $urlNube
        if ($esquema) { $env:DB_SCHEMA = $esquema }
    }
    try {
        $salida = & $py @argumentos 2>&1
        $codigo = $LASTEXITCODE
    }
    finally {
        Restaurar "DATABASE_URL" $antesUrl
        Restaurar "DB_SCHEMA" $antesEsquema
        Restaurar "PYTHONUTF8" $antesPy
    }
    return [pscustomobject]@{ Codigo = $codigo; Salida = (($salida | ForEach-Object { [string]$_ }) -join "`n") }
}

function Chequear([string]$nombre, [bool]$usaNube, [string]$esquema) {
    $r = Ejecutar $usaNube $esquema @("manage.py", "migrate", "--check", "--skip-checks")
    return [pscustomobject]@{ Nombre = $nombre; UsaNube = $usaNube; Esquema = $esquema; Ok = ($r.Codigo -eq 0); Salida = $r.Salida }
}

function RespaldarEstado([string]$nombre, [bool]$usaNube, [string]$esquema) {
    $archivo = Join-Path $respaldos "migraciones_$nombre.txt"
    $r = Ejecutar $usaNube $esquema @("manage.py", "showmigrations", "--plan")
    $r.Salida | Set-Content -LiteralPath $archivo -Encoding UTF8
    Info "  respaldo: $archivo"
}

function Aplicar([string]$nombre, [bool]$usaNube, [string]$esquema) {
    RespaldarEstado $nombre $usaNube $esquema
    if (-not $usaNube) {
        $bd = Join-Path $raiz "datos\chambatex.sqlite3"
        $destino = Join-Path $respaldos "chambatex.sqlite3"
        & $py -c "import sqlite3,sys; a=sqlite3.connect(sys.argv[1]); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close(); a.close()" $bd $destino
        if ($LASTEXITCODE -ne 0) { Fallar "No se pudo respaldar la BD local" }
        Info "  respaldo: $destino"
    }
    $r = Ejecutar $usaNube $esquema @("manage.py", "migrate", "--noinput")
    if ($r.Codigo -ne 0) { Fallar "No se pudo migrar $nombre`n$($r.Salida)" }
    Info "  migrado $nombre"
}

function Candado([string[]]$argumentos) {
    $salida = & $py (Join-Path $raiz "scripts\candado_deploy.py") @argumentos 2>&1
    $codigo = $LASTEXITCODE
    $salida | ForEach-Object { Info "  $_" }
    return $codigo
}

function Desplegar() {
    # 06-12-2026: un solo deploy a la vez y solo lo que está en un commit (ver scripts/candado_deploy.py).
    $agente = if ($env:AGENTE) { $env:AGENTE } else { "desconocido" }
    if ((Candado @("tomar", "--agente", $agente, "--pid", "$PID")) -ne 0) { Fallar "No se pudo tomar el candado del deploy (motivo arriba)." }
    try { DesplegarConCandado $agente }
    finally { Candado @("soltar", "--pid", "$PID") | Out-Null }
}

function DesplegarConCandado([string]$agente) {
    if (-not $IncluirSinCommit) {
        if ((Candado @("arbol")) -ne 0) { Fallar "Árbol con cambios sin commit (usa -IncluirSinCommit solo si Percy lo aprueba)." }
    }
    # 07-12-2026 (Percy): servidores duplicados en :8100 (o un http.server suelto) confunden la verificación local
    if ((Candado @("servidores", "8100")) -ne 0) { Fallar "Hay servidores duplicados en :8100. Avisa a Percy con la lista de arriba." }
    & git.exe -C $raiz fetch --quiet origin 2>&1 | Out-Null
    $sinSubir = @(& git.exe -C $raiz rev-list "origin/main..HEAD" 2>$null)
    if ($sinSubir.Count -gt 0) { Info "AVISO: HEAD tiene $($sinSubir.Count) commit(s) que no están en origin/main. Haz push después." }

    $copia = Join-Path $respaldos "sitio"
    New-Item -ItemType Directory -Path $copia -Force | Out-Null
    # Se sube exactamente HEAD (git archive). La superposición del working tree solo con -IncluirSinCommit.
    $zip = Join-Path $respaldos "repo.zip"
    & git.exe -C $raiz archive --format=zip --output=$zip HEAD 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar "git archive falló con código $LASTEXITCODE" }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $copia)

    $modificados = @()
    $sinSeguir = @()
    if ($IncluirSinCommit) {
        $modificados = @(& git.exe -C $raiz diff --name-only --diff-filter=ACMR)
        $sinSeguir = @(& git.exe -C $raiz ls-files --others --exclude-standard)
        Info "AVISO -IncluirSinCommit: se suben también cambios sin commit:"
    }
    foreach ($rel in @($modificados + $sinSeguir)) {
        if ($rel -match '^(datos|media|tests|scripts|telegram_bot|\.agentes|publicidad)(/|\\)') { continue }
        if ($rel -match '(^|/)\.env' -or $rel -match '\.bak') { continue }
        # De los archivos nuevos solo se suben migraciones; el resto son scripts, capturas o publicidad.
        if (($sinSeguir -contains $rel) -and ($rel -notmatch '/migrations/[^/]+\.py$')) { continue }
        $origenArchivo = Join-Path $raiz $rel
        if (-not (Test-Path -LiteralPath $origenArchivo)) { continue }
        $destinoArchivo = Join-Path $copia $rel
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destinoArchivo) | Out-Null
        Copy-Item -LiteralPath $origenArchivo -Destination $destinoArchivo -Force
        Info "    + $rel"
    }
    if ((Candado @("revisar", $copia)) -ne 0) { Fallar "La copia cambia el logo o los iconos." }
    $proyectoVercel = Join-Path $raiz ".vercel\project.json"
    if (-not (Test-Path -LiteralPath $proyectoVercel)) { Fallar "Falta el enlace al proyecto Vercel de ChambaTex." }
    if (Test-Path -LiteralPath $proyectoVercel) {
        $destinoProyecto = Join-Path $copia ".vercel\project.json"
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destinoProyecto) | Out-Null
        Copy-Item -LiteralPath $proyectoVercel -Destination $destinoProyecto -Force
    }

    $antesUrl = $env:DATABASE_URL
    $antesEsquema = $env:DB_SCHEMA
    $antesSecret = $env:SECRET_KEY
    $antesDebug = $env:DEBUG
    Remove-Item Env:DATABASE_URL, Env:DB_SCHEMA -ErrorAction SilentlyContinue
    $env:SECRET_KEY = "verificacion-local-no-produccion"
    $env:DEBUG = "1"
    try {
        Push-Location $copia
        $salida = & $py manage.py check 2>&1
        $codigo = $LASTEXITCODE
        if ($codigo -eq 0) {
            $salida = & $py manage.py makemigrations --check --dry-run 2>&1
            $codigo = $LASTEXITCODE
        }
    }
    finally {
        Pop-Location
        Restaurar "DATABASE_URL" $antesUrl
        Restaurar "DB_SCHEMA" $antesEsquema
        Restaurar "SECRET_KEY" $antesSecret
        Restaurar "DEBUG" $antesDebug
    }
    if ($codigo -ne 0) { Fallar "La copia limpia no pasó check/makemigrations:`n$($salida | Out-String)" }

    # Vercel (Hobby) bloquea el deploy si el autor del commit no es miembro del equipo. La copia temporal se
    # sube SIN .git para que Vercel use la sesión autenticada del CLI (método probado el 01-12-2026 14:50).
    # El historial real del repo no se toca.
    $quienJson = & npx.cmd --yes vercel@latest whoami --json 2>$null
    $quien = $quienJson | ConvertFrom-Json
    if (-not $quien.email) { Fallar "No se pudo leer el usuario de Vercel" }
    if (Test-Path -LiteralPath (Join-Path $copia ".git")) {
        Remove-Item -LiteralPath (Join-Path $copia ".git") -Recurse -Force
    }

    $log = Join-Path $respaldos "vercel.log"
    # 09-12-2026: antes el deploy corría en $raiz (la carpeta con .git), no en la copia: Vercel leía el commit
    # y, con el árbol limpio, bloqueaba con «The commit author doesn't have access to this team». Además subía
    # el working tree y no HEAD. Ahora se despliega SIEMPRE desde la copia sin .git.
    & git.exe -C $copia rev-parse --git-dir 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { Fallar "La copia $copia está dentro de un repo git; Vercel tomaría el autor del commit." }
    Info "Desplegando desde $copia ..."
    Push-Location -LiteralPath $copia
    try {
        & npx.cmd --yes vercel@latest deploy --prod --yes 2>&1 | Tee-Object -FilePath $log | ForEach-Object { Write-Host $_ }
        $codigoVercel = $LASTEXITCODE
    }
    finally { Pop-Location }
    if ($codigoVercel -ne 0) { Fallar "Vercel deploy falló; revisa $log" }
    if ((Get-Content -LiteralPath $log -Raw) -match "TEAM_ACCESS_REQUIRED|deployment_blocked") {
        Fallar "Vercel bloqueó el deploy por el autor del commit. NO cambies git config ni invites a nadie: revisa que se despliegue desde la copia sin .git ($log)."
    }

    $contenido = Get-Content -LiteralPath $log -Raw
    $encontradas = [regex]::Matches($contenido, "https://[a-z0-9-]+\.vercel\.app")
    $url = if ($encontradas.Count) { $encontradas[$encontradas.Count - 1].Value } else { "https://chambatex.vercel.app" }
    Info "URL: $url"
    Candado @("anotar", $url, "--agente", $agente) | Out-Null
    foreach ($ruta in @("/salud/", "/", "/avisos/", "/cuenta/entrar/", "/avisos/planes/")) {
        try {
            $resp = Invoke-WebRequest -UseBasicParsing -Uri "$url$ruta" -Headers @{ "Cache-Control" = "no-cache" } -TimeoutSec 30
            Info "  $ruta -> $($resp.StatusCode)"
        }
        catch {
            Info "  $ruta -> FALLÓ: $($_.Exception.Message)"
        }
    }
}

Info "ChambaTex: revisando migraciones antes de desplegar..."
$modelos = Ejecutar $false "" @("manage.py", "makemigrations", "--check", "--dry-run")
if ($modelos.Codigo -ne 0) { Fallar "Hay cambios en modelos sin migración:`n$($modelos.Salida)" }
Info "Modelos: sin cambios pendientes"

$estados = @(
    (Chequear "local" $false ""),
    (Chequear "produccion" $true ""),
    (Chequear "desarrollo" $true "dev")
)
foreach ($e in $estados) { Info ("{0}: {1}" -f $e.Nombre, $(if ($e.Ok) { "OK" } else { "PENDIENTE" })) }

$pendientes = @($estados | Where-Object { -not $_.Ok })
if ($pendientes.Count -gt 0) {
    Info "Faltan migraciones en: $(($pendientes | ForEach-Object { $_.Nombre }) -join ', ')"
    if (-not $Aplicar) { Fallar "Corre con -Aplicar para respaldar y aplicar, o aplica las migraciones a mano antes de desplegar." }
    foreach ($p in $pendientes) { Aplicar $p.Nombre $p.UsaNube $p.Esquema }
    $estados = @(
        (Chequear "local" $false ""),
        (Chequear "produccion" $true ""),
        (Chequear "desarrollo" $true "dev")
    )
    foreach ($e in $estados) { Info ("{0}: {1}" -f $e.Nombre, $(if ($e.Ok) { "OK" } else { "PENDIENTE" })) }
    if (@($estados | Where-Object { -not $_.Ok }).Count -gt 0) { Fallar "Siguen migraciones pendientes después de aplicar" }
}
else {
    Info "Todo al día en local, producción y desarrollo."
}

if ($Desplegar) { Desplegar } else { Info "Sin deploy: pasa -Desplegar cuando quieras publicar." }
Info "Respaldos y logs en: $respaldos"
