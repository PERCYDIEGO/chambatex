# Trae a ChambaTex lo nuevo que juntó el buscador de la fuente (talleres y servicios).
# Lo corre la tarea programada «ChambaTex - sincronizar buscador» cada día; también se puede correr a mano.
# Solo LEE la Central del monitor: no la reinicia ni toca sus archivos.
# Timeout: 45 minutos máximo (mismo que el script original)
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$log = Join-Path $raiz "datos\sincronizar.log"
$json = Join-Path $raiz "datos\fuentes.json"
$monitorDir = Join-Path $raiz "..\monitor-scraping"
if (-not (Test-Path $monitorDir)) { Anotar "ERROR | no existe monitor-scraping en $monitorDir"; exit 1 }
$exportar = Join-Path $raiz "scripts\exportar_fuentes.py"
$pyChamba = Join-Path $raiz ".venv\Scripts\python.exe"
# Conexión a la nube: pooler primero (IPv4), directa solo de respaldo. Nunca se escribe a mano.
. (Join-Path $PSScriptRoot "conexion_nube.ps1")
$MAX_MINUTOS = 90

# PYTHONPATH debe incluir monitor-scraping para los imports de zona_lima y demás
if (-not $env:PYTHONPATH) { $env:PYTHONPATH = $monitorDir } else { $env:PYTHONPATH = "$monitorDir;$env:PYTHONPATH" }

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $log -Encoding utf8 }

# Reporte de progreso de la actualización hacia la web (admin + Telegram).
# vigilar_actualizacion.ps1 deja CHAMBATEX_ACTUALIZACION_ID en el entorno; si falta (ejecución a mano),
# no se rompe nada: solo no se anota el avance.
$id = $env:CHAMBATEX_ACTUALIZACION_ID
function Progreso($pct, $etapa) {
    if (-not $id) { return }
    & $pyChamba manage.py actualizacion progreso --id $id --porcentaje $pct --etapa $etapa 2>&1 | Out-Null
}

try {
    Set-Location $raiz -ErrorAction Stop
    $inicio = Get-Date
    Progreso 0 "Exportando anuncios del buscador"
    $exp = & $pyChamba $exportar 2>&1
    if ($LASTEXITCODE -ne 0) { throw "exportar: $($exp | Select-Object -Last 1)" }
    if ((Get-Date) - $inicio -gt (New-TimeSpan -Minutes $MAX_MINUTOS)) { throw "exportar: pasaron $MAX_MINUTOS min sin terminar" }
    Progreso 30 "Anuncios exportados, importando fichas"
    $imp = & $pyChamba manage.py importar_hipertex --archivo datos/fuentes.json 2>&1
    if ($LASTEXITCODE -ne 0) { throw "importar: $($imp | Select-Object -Last 1)" }
    if ((Get-Date) - $inicio -gt (New-TimeSpan -Minutes $MAX_MINUTOS)) { throw "importar: pasaron $MAX_MINUTOS min sin terminar" }
    # Reenvía los hitos de progreso que escribe importar_hipertex (líneas PROGRESO|%|etapa a stdout)
    foreach ($linea in $imp) {
        if ($linea -match "^PROGRESO\|(\d+)\|(.+)$") {
            Progreso [int]$matches[1] $matches[2]
        }
    }
    Progreso 90 "Fichas importadas, terminando"
    Anotar "OK | $($exp | Select-Object -Last 1) | $($imp | Select-Object -Last 1)"
}
catch {
    Anotar "ERROR | $_"
    exit 1
}
finally {
    Progreso 100 "Listo"
    # el JSON intermedio tiene celulares en claro: no se queda en disco
    # Pero si se cortó por error, dejamos el archivo para reintentar sin recargar
    if ($Error.Count -eq 0) {
        if (Test-Path $json) { Remove-Item $json -Force }
    }
}
