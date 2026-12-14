# Percy 03-12-2026: avisos al celular de «Para ti». La tarea «ChambaTex - avisos al celular» corre esto cada hora
# (se crea con scripts\registrar_tarea_avisos.ps1). El comando decide a quién avisar: máximo 1 aviso cada 4 h,
# de 8 a 21 h; el maquinista sin «Alerta al toque», un resumen al día desde las 17 h.
# Es un proceso corto: no deja nada abierto. Usa la base de la web (.env.nube) y las claves VAPID de .env.
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$py = Join-Path $raiz ".venv\Scripts\python.exe"
$nube = Join-Path $raiz ".env.nube"
$log = Join-Path $raiz "datos\avisos_celular.log"
if (-not (Test-Path $nube)) { exit 0 }
$cfg = @{}
Get-Content $nube | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $cfg[$k] = $v }
$env:DATABASE_URL = "postgresql://postgres.$($cfg.PROD_REF):$($cfg.PROD_DB_PASSWORD)@$($cfg.PROD_POOLER):5432/postgres?sslmode=require"
$env:PYTHONUTF8 = "1"
# Avisos por WhatsApp (Meta): si .env.nube tiene WHATSAPP_TOKEN, WHATSAPP_PHONE_ID y WHATSAPP_PLANTILLA_NOVEDADES
foreach ($k in @("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID", "WHATSAPP_PLANTILLA_NOVEDADES")) { if ($cfg[$k]) { Set-Item -Path "Env:$k" -Value $cfg[$k] } }
# 14-12-2026: el resumen de «Alerta al toque» sale por Telegram; el token vive en telegram_bot\.env (no en .env)
$env:SITIO_URL = "https://www.chambatex.pe"
$telegramEnv = Join-Path $raiz "telegram_bot\.env"
if (Test-Path $telegramEnv) {
    Get-Content $telegramEnv | Where-Object { $_ -match "^TELEGRAM_TOKEN=|^OWNER_ID=" } | ForEach-Object {
        $k, $v = $_ -split "=", 2
        Set-Item -Path $(if ($k -eq "OWNER_ID") { "Env:TELEGRAM_CHAT_ID" } else { "Env:$k" }) -Value $v.Trim().Trim('"').Trim("'")
    }
}
Set-Location $raiz
try {
    $salida = & $py manage.py novedades enviar 2>&1 | Select-Object -Last 1
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $salida" | Add-Content -Path $log -Encoding utf8
    # 14-12-2026: resumen diario de «Alerta al toque» para las listas de difusión (una vez al día; el comando lo controla)
    $salida = & $py manage.py resumen_alertas 2>&1 | Select-Object -Last 1
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $salida" | Add-Content -Path $log -Encoding utf8
} finally {
    Remove-Item Env:DATABASE_URL, Env:WHATSAPP_TOKEN, Env:WHATSAPP_PHONE_ID, Env:WHATSAPP_PLANTILLA_NOVEDADES, Env:TELEGRAM_TOKEN, Env:TELEGRAM_CHAT_ID, Env:SITIO_URL -ErrorAction SilentlyContinue
}
