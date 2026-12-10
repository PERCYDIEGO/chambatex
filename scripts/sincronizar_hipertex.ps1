# Trae a ChambaTex lo nuevo que juntó el buscador de Hipertex (talleres y servicios).
# Lo corre la tarea programada «ChambaTex - sincronizar buscador» cada día; también se puede correr a mano.
# Solo LEE la Central de Hipertex: no la reinicia ni toca sus archivos.
# Sin "Stop": en Windows PowerShell 5.1 un aviso en stderr cortaría el script; se mira $LASTEXITCODE
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$telegramEnv = Join-Path $raiz "telegram_bot\.env"
if (Test-Path $telegramEnv) {
    $telegram = @{}
    Get-Content $telegramEnv -Encoding UTF8 | Where-Object { $_ -match "^TELEGRAM_TOKEN=|^OWNER_ID=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $telegram[$k] = $v.Trim().Trim('"').Trim("'") }
    if ($telegram.TELEGRAM_TOKEN) { $env:TELEGRAM_TOKEN = $telegram.TELEGRAM_TOKEN }
    if ($telegram.OWNER_ID) { $env:TELEGRAM_CHAT_ID = $telegram.OWNER_ID }
}
$log = Join-Path $raiz "datos\sincronizar.log"
$json = Join-Path $raiz "datos\hipertex.json"
$pyHipertex = "D:\proyectos\hipertex\hipertex-publicar\.venv\Scripts\python.exe"
$pyChamba = Join-Path $raiz ".venv\Scripts\python.exe"
# 25-11-2026: sin esto Python junta la salida y la barra de avance se quedaba quieta (62 %) hasta el final
$env:PYTHONUNBUFFERED = "1"
# Percy 25-11-2026: «solo de los últimos 7 días siempre»; y no se vuelven a subir las fichas que no cambiaron
$DIAS = 7
# Percy 09-12-2026: «máquinas y personal, últimos 30 días» (los demás avisos y las fichas siguen con 7)
$DIAS_LARGOS = 30
# Percy 09-12-2026: «a 14 días» los pedidos de clientes (servicios y «ofrezco mi trabajo» entran con los leads de 30 y se ven 14)
$DIAS_CLIENTES = 14
$script:ultimoProgreso = [datetime]::MinValue

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $log -Encoding utf8 }

function Progreso($porcentaje, $etapa, [switch]$siempre) {
    if (-not $env:CHAMBATEX_ACTUALIZACION_ID) { return }
    # cada aviso abre Python y se conecta a la web (~4 s): como mucho uno cada 20 s
    if (-not $siempre -and ((Get-Date) - $script:ultimoProgreso).TotalSeconds -lt 20) { return }
    $script:ultimoProgreso = Get-Date
    $nube = Join-Path $raiz ".env.nube"
    if (-not (Test-Path $nube)) { return }
    $cfg = @{}
    Get-Content $nube | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $cfg[$k] = $v }
    $anterior = $env:DATABASE_URL
    $env:DATABASE_URL = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"
    $env:PYTHONUTF8 = "1"
    try {
        & $pyChamba manage.py actualizacion progreso --id $env:CHAMBATEX_ACTUALIZACION_ID --porcentaje $porcentaje --etapa $etapa 2>&1 | Out-Null
    }
    finally {
        if ($anterior) { $env:DATABASE_URL = $anterior } else { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue }
    }
}

# 24-11-2026 (council): dos corridas a la vez se borraban el JSON una a la otra: candado de archivo
$candado = Join-Path $raiz "datos\sincronizar.lock"
if ((Test-Path $candado) -and ((Get-Item $candado).LastWriteTime -lt (Get-Date).AddHours(-1))) { Remove-Item $candado -Force }
try { $lock = [IO.File]::Open($candado, 'CreateNew', 'Write', 'None') }
catch { Anotar "OMITIDA | ya hay otra sincronización corriendo"; exit 0 }

try {
    Set-Location $raiz -ErrorAction Stop
    $exp = & $pyHipertex (Join-Path $raiz "scripts\exportar_hipertex.py") 2>&1
    if ($LASTEXITCODE -ne 0) { throw "exportar: $($exp | Select-Object -Last 1)" }
    Progreso 10 "Anuncios exportados" -siempre
    $lineasImp = @()
    & $pyChamba manage.py importar_hipertex --dias $DIAS --dias-largos $DIAS_LARGOS --saltar-iguales 2>&1 | ForEach-Object {
        $lineasImp += [string]$_
        if ("$_" -match '^PROGRESO\|(\d+)\|(.+)$') { Progreso ([int]$Matches[1]) $Matches[2] }
    }
    if ($LASTEXITCODE -ne 0) { throw "importar: $($lineasImp | Select-Object -Last 1)" }
    Progreso 57 "Fichas en la PC al día" -siempre
    # Percy 19-11-2026: cada «se necesita costurero» de un taller = aviso aparte (servicio = ficha, personal = aviso)
    $avp = & $pyChamba manage.py importar_avisos_personal --dias $DIAS_LARGOS 2>&1
    if ($LASTEXITCODE -ne 0) { Anotar "ERROR avisos personal | $($avp | Select-Object -Last 1)" }
    # Percy 25-11-2026: pedidos de clientes = solo resumen anónimo (prenda, cantidad, zona, fecha), sin contacto
    $ped = & $pyChamba manage.py importar_pedidos_clientes --dias $DIAS_CLIENTES 2>&1
    if ($LASTEXITCODE -ne 0) { Anotar "ERROR pedidos clientes | $($ped | Select-Object -Last 1)" }
    # Percy 07-12-2026: las fichas importadas salen del Directorio; lo que publicaron (ventas, servicios, chamba) = aviso
    $avl = & $pyChamba manage.py importar_avisos_leads --dias $DIAS_LARGOS 2>&1
    if ($LASTEXITCODE -ne 0) { Anotar "ERROR avisos leads | $($avl | Select-Object -Last 1)" }
    Progreso 60 "Avisos en la PC al día" -siempre
    Anotar "OK | $($exp | Select-Object -Last 1) | $($lineasImp | Select-Object -Last 1)"

    # La web en la nube (Supabase): mismo archivo, misma regla (no toca fichas con dueño).
    # Las claves viven en .env.nube (solo en esta PC). Si falla la nube, la PC ya quedó al día.
    $nube = Join-Path $raiz ".env.nube"
    if (Test-Path $nube) {
        $cfg = @{}
        Get-Content $nube | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $cfg[$k] = $v }
        $env:DATABASE_URL = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"
        # fotos de anuncios al Storage de Supabase (18-11-2026): sin esto quedarían solo en la PC
        $env:SUPABASE_URL = $cfg.PROD_SUPABASE_URL
        $env:SUPABASE_SERVICE_KEY = $cfg.PROD_SUPABASE_SERVICE_KEY
        $env:PYTHONUTF8 = "1"
        Progreso 62 "Subiendo fichas a la web" -siempre
        # 19-11-2026: si la nube no tiene todas las migraciones del código local, importar fallaría: se omite y se anota
        $null = & $pyChamba manage.py migrate --check --skip-checks 2>&1
        if ($LASTEXITCODE -ne 0) { Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY; Anotar "NUBE OMITIDA | faltan migraciones en la nube: aplicarlas y desplegar"; return }
        $lineasSub = @()
        # aquí la BD ya es la de la web: el importador anota el avance él mismo (sin abrir otro Python)
        $env:CHAMBATEX_PROGRESO_NUBE = "62:34"
        & $pyChamba manage.py importar_hipertex --dias $DIAS --dias-largos $DIAS_LARGOS --saltar-iguales 2>&1 | ForEach-Object {
            $lineasSub += [string]$_
            if ("$_" -match '^PROGRESO\|(\d+)\|(.+)$') { Progreso ([int]([int]$Matches[1] * 35 / 100 + 62)) $Matches[2] }
        }
        $codigo = $LASTEXITCODE
        Remove-Item Env:CHAMBATEX_PROGRESO_NUBE -ErrorAction SilentlyContinue
        if ($codigo -eq 0) {
            Progreso 96 "Subiendo avisos a la web" -siempre
            $sub2 = & $pyChamba manage.py importar_avisos_personal --dias $DIAS_LARGOS 2>&1
            if ($LASTEXITCODE -ne 0) { Anotar "ERROR nube avisos personal | $($sub2 | Select-Object -Last 1)" }
            $sub3 = & $pyChamba manage.py importar_pedidos_clientes --dias $DIAS_CLIENTES 2>&1
            if ($LASTEXITCODE -ne 0) { Anotar "ERROR nube pedidos clientes | $($sub3 | Select-Object -Last 1)" }
            $sub4 = & $pyChamba manage.py importar_avisos_leads --dias $DIAS_LARGOS 2>&1
            if ($LASTEXITCODE -ne 0) { Anotar "ERROR nube avisos leads | $($sub4 | Select-Object -Last 1)" }
        }
        Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY
        if ($codigo -ne 0) { Anotar "ERROR nube | $($lineasSub | Select-Object -Last 1)" }
        else { Progreso 98 "Subida a la web lista" -siempre; Anotar "OK nube | $($lineasSub | Select-Object -Last 1)" }
    }
}
catch {
    Anotar "ERROR | $_"
    exit 1
}
finally {
    $lock.Close(); Remove-Item $candado -Force -ErrorAction SilentlyContinue
    # el JSON intermedio tiene celulares en claro: no se queda en disco
    if (Test-Path $json) { Remove-Item $json -Force }
}
