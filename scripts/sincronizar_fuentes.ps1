# Trae a ChambaTex lo nuevo que juntó el buscador de la fuente (talleres y servicios).
# Lo corre la tarea programada «ChambaTex - sincronizar buscador» cada día; también se puede correr a mano.
# Solo LEE la Central del monitor: no la reinicia ni toca sus archivos.
# Sin "Stop": en Windows PowerShell 5.1 un aviso en stderr cortaría el script; se mira $LASTEXITCODE
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$log = Join-Path $raiz "datos\sincronizar.log"
$json = Join-Path $raiz "datos\fuentes.json"
$monitorDir = (Resolve-Path (Join-Path $raiz "..\..\monitor-scraping")).Path
$registroPath = Join-Path $monitorDir "datos\registro_cuentas.json"
$exportar = Join-Path $raiz "scripts\exportar_fuentes.py"
$pyChamba = Join-Path $raiz ".venv\Scripts\python.exe"

# PYTHONPATH debe incluir monitor-scraping para los imports de zona_lima y demás
if (-not $env:PYTHONPATH) { $env:PYTHONPATH = $monitorDir } else { $env:PYTHONPATH = "$monitorDir;$env:PYTHONPATH" }

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $log -Encoding utf8 }

try {
    Set-Location $raiz -ErrorAction Stop
    $exp = & $pyChamba $exportar 2>&1
    if ($LASTEXITCODE -ne 0) { throw "exportar: $($exp | Select-Object -Last 1)" }
    $imp = & $pyChamba manage.py importar_hipertex 2>&1
    if ($LASTEXITCODE -ne 0) { throw "importar: $($imp | Select-Object -Last 1)" }
    Anotar "OK | $($exp | Select-Object -Last 1) | $($imp | Select-Object -Last 1)"
}
catch {
    Anotar "ERROR | $_"
    exit 1
}
finally {
    # el JSON intermedio tiene celulares en claro: no se queda en disco
    if (Test-Path $json) { Remove-Item $json -Force }
}