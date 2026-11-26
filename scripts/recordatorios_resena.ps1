# Corre manage.py recordatorios_resena contra la base de produccion.
# Lo llama la tarea diaria "ChambaTex - recordatorios de resena".
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$cfg = @{}
Get-Content -LiteralPath (Join-Path $raiz ".env.nube") | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object {
    $k, $v = $_ -split "=", 2
    $cfg[$k] = $v.Trim()
}
$env:DATABASE_URL = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"
$env:SITIO_URL = "https://chambatex.vercel.app"
$env:PYTHONUTF8 = "1"
$env:PYTHONUNBUFFERED = "1"

$telegramEnv = Join-Path $raiz "telegram_bot\.env"
if (Test-Path $telegramEnv) {
    $telegram = @{}
    Get-Content $telegramEnv | Where-Object { $_ -match "^TELEGRAM_TOKEN=|^OWNER_ID=" } | ForEach-Object {
        $k, $v = $_ -split "=", 2
        $telegram[$k] = $v.Trim().Trim('"').Trim("'")
    }
    if ($telegram.TELEGRAM_TOKEN) { $env:TELEGRAM_TOKEN = $telegram.TELEGRAM_TOKEN }
    if ($telegram.OWNER_ID) { $env:TELEGRAM_CHAT_ID = $telegram.OWNER_ID }
}

$log = Join-Path $raiz "datos\recordatorios_resena.log"
& (Join-Path $raiz ".venv\Scripts\python.exe") (Join-Path $raiz "manage.py") recordatorios_resena 2>&1 | Add-Content -Path $log -Encoding utf8
"$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') exit=$LASTEXITCODE" | Add-Content -Path $log -Encoding utf8
exit $LASTEXITCODE
