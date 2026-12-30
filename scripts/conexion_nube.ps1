# 13-12-2026: ÚNICO lugar donde se arma la conexión de las cargas de leads a la base de la web (Supabase).
# Lo usan vigilar_actualizacion.ps1 y sincronizar_hipertex.ps1:  . (Join-Path $PSScriptRoot "conexion_nube.ps1")
# (el nombre del script queda como referencia histórica; ahora lee de datos/fuentes.json)
# 1.º el pooler (IPv4: anda en cualquier internet). 2.º la dirección directa db.<ref>.supabase.co, que es SOLO IPv6:
# el 13-12 (08:27-09:30) la carga usaba solo esa y falló todo ese rato; «avisos al celular», por el pooler, sí entró.
# No pongas una sola dirección a mano en los otros scripts: la prueba tests/test_actualizacion_leads.py lo rechaza.

function Leer-Nube([string]$archivo) {
    $cfg = @{}
    Get-Content $archivo -Encoding UTF8 | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $cfg[$k] = $v.Trim() }
    return $cfg
}

function Responde([string]$servidor) {
    if (-not $servidor) { return $false }
    foreach ($ip in $(try { [Net.Dns]::GetHostAddresses($servidor) } catch { @() })) {
        $tcp = New-Object Net.Sockets.TcpClient($ip.AddressFamily)
        try { if ($tcp.ConnectAsync($ip, 5432).Wait(5000) -and $tcp.Connected) { return $true } } catch { } finally { $tcp.Close() }
    }
    return $false
}

# Con -EsperarMin, si no hay internet (la laptop recién despierta) espera hasta N minutos antes de rendirse.
function Url-Nube($cfg, [int]$EsperarMin = 0) {
    $comun = "?sslmode=require&connect_timeout=15&keepalives=1&keepalives_idle=30&keepalives_interval=10&keepalives_count=5"
    $clave = $cfg.PROD_DB_PASSWORD
    $directo = "db.$($cfg.PROD_REF).supabase.co"
    $urlPooler = "postgresql://postgres.$($cfg.PROD_REF):${clave}@$($cfg.PROD_POOLER):5432/postgres$comun"
    $limite = (Get-Date).AddMinutes($EsperarMin)
    while ($true) {
        if (Responde $cfg.PROD_POOLER) { return $urlPooler }
        if (Responde $directo) { return "postgresql://postgres:${clave}@${directo}:5432/postgres$comun" }
        if ((Get-Date) -ge $limite) { return $urlPooler }   # nadie responde: que Python diga el error
        Start-Sleep -Seconds 15
    }
}
