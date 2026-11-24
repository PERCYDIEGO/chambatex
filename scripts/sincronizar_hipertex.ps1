# Trae a ChambaTex lo nuevo que juntó el buscador de Hipertex (talleres y servicios).
# Lo corre la tarea programada «ChambaTex - sincronizar buscador» cada día; también se puede correr a mano.
# Solo LEE la Central de Hipertex: no la reinicia ni toca sus archivos.
# Sin "Stop": en Windows PowerShell 5.1 un aviso en stderr cortaría el script; se mira $LASTEXITCODE
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$log = Join-Path $raiz "datos\sincronizar.log"
$json = Join-Path $raiz "datos\hipertex.json"
$pyHipertex = "D:\proyectos\hipertex\hipertex-publicar\.venv\Scripts\python.exe"
$pyChamba = Join-Path $raiz ".venv\Scripts\python.exe"

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $log -Encoding utf8 }

try {
    Set-Location $raiz -ErrorAction Stop
    $exp = & $pyHipertex (Join-Path $raiz "scripts\exportar_hipertex.py") 2>&1
    if ($LASTEXITCODE -ne 0) { throw "exportar: $($exp | Select-Object -Last 1)" }
    $imp = & $pyChamba manage.py importar_hipertex 2>&1
    if ($LASTEXITCODE -ne 0) { throw "importar: $($imp | Select-Object -Last 1)" }
    # Percy 19-11-2026: cada «se necesita costurero» de un taller = aviso aparte (servicio = ficha, personal = aviso)
    $avp = & $pyChamba manage.py importar_avisos_personal 2>&1
    if ($LASTEXITCODE -ne 0) { Anotar "ERROR avisos personal | $($avp | Select-Object -Last 1)" }
    Anotar "OK | $($exp | Select-Object -Last 1) | $($imp | Select-Object -Last 1)"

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
        # 19-11-2026: si la nube no tiene todas las migraciones del código local, importar fallaría: se omite y se anota
        $null = & $pyChamba manage.py migrate --check 2>&1
        if ($LASTEXITCODE -ne 0) { Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY; Anotar "NUBE OMITIDA | faltan migraciones en la nube: aplicarlas y desplegar"; return }
        $sub = & $pyChamba manage.py importar_hipertex 2>&1
        $codigo = $LASTEXITCODE
        if ($codigo -eq 0) { $sub2 = & $pyChamba manage.py importar_avisos_personal 2>&1; if ($LASTEXITCODE -ne 0) { Anotar "ERROR nube avisos personal | $($sub2 | Select-Object -Last 1)" } }
        Remove-Item Env:DATABASE_URL, Env:SUPABASE_URL, Env:SUPABASE_SERVICE_KEY
        if ($codigo -ne 0) { Anotar "ERROR nube | $($sub | Select-Object -Last 1)" }
        else { Anotar "OK nube | $($sub | Select-Object -Last 1)" }
    }
}
catch {
    Anotar "ERROR | $_"
    exit 1
}
finally {
    # el JSON intermedio tiene celulares en claro: no se queda en disco
    if (Test-Path $json) { Remove-Item $json -Force }
}
