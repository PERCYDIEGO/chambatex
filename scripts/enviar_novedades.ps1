# Percy 03-12-2026: avisos al celular (Web Push) de las novedades de «Para ti».
# La tarea «ChambaTex - avisos al celular» corre esto cada hora de 8 a 21 h contra la base de la web
# (se crea con scripts\registrar_tarea_novedades.ps1).
#   ... -Simular   → dice a quién avisaría, sin enviar nada
# La clave privada VAPID vive solo aquí (.env.nube); nunca va a Vercel ni al repo.
param([switch]$Simular)

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$py = Join-Path $raiz ".venv\Scripts\python.exe"
$nube = Join-Path $raiz ".env.nube"
$log = Join-Path $raiz "datos\novedades.log"

function Anotar($texto) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $texto" | Add-Content -Path $log -Encoding utf8 }

if (-not (Test-Path $nube)) { Anotar "Sin .env.nube: no hay base de la web"; exit 0 }
if (-not (Test-Path $py)) { Anotar "Falta $py"; exit 1 }

$cfg = @{}
Get-Content $nube | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object {
    $k, $v = $_ -split "=", 2
    $cfg[$k] = $v.Trim()
}
$env:DATABASE_URL = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"
$env:VAPID_PUBLICO = $cfg.VAPID_PUBLICO
$env:VAPID_PRIVADO = $cfg.VAPID_PRIVADO
if ($cfg.VAPID_CONTACTO) { $env:VAPID_CONTACTO = $cfg.VAPID_CONTACTO }
$env:PYTHONUTF8 = "1"

Set-Location $raiz
$argumentos = @("manage.py", "novedades", "enviar")
if ($Simular) { $argumentos += "--simular" }
$salida = & $py @argumentos 2>&1
$codigo = $LASTEXITCODE
Anotar ("novedades" + $(if ($Simular) { " (simular)" } else { "" }) + ": " + (($salida | ForEach-Object { [string]$_ }) -join " | "))
exit $codigo
