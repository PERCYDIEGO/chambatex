$dir = "D:\proyectos\chambatex"
$port = 8100

# 1) Matar dueño del puerto 8100
$conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($conn) { $p = $conn.OwningProcess; Get-Process -Id $p -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2

# 2) Asegurar que no quede ningún python de chambatex
Get-Process -Name pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt (Get-Date).AddMinutes(-15) } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 1

# 3) Lanzar
$venv = "$dir\.venv\Scripts\pythonw.exe"
$si = New-Object System.Diagnostics.ProcessStartInfo
$si.FileName = $venv
$si.Arguments = "manage.py runserver 127.0.0.1:8100 --noreload"
$si.WorkingDirectory = $dir
$si.CreateNoWindow = $true
$si.UseShellExecute = $false
$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $si
$proc.Start() | Out-Null
Start-Sleep -Seconds 9

Write-Host "SERVER_PID=$($proc.Id)"
# 4) Verificar cada ruta
$base = "http://127.0.0.1:8100/"
$routes = @("/", "/talleres/", "/maquinistas/", "/proveedores/", "/tiendas/", "/sastres/", "/rectas/", "/rematches/")
foreach ($r in $routes) {
    try {
        $wc = New-Object System.Net.WebClient
        $html = $wc.DownloadString($base + $r)
        Write-Host "ROUTE $r HTTP=OK size=$([System.Text.Encoding]::UTF8.GetByteCount($html))"
    } catch {
        Write-Host "ROUTE $r HTTP=FAIL"
    }
}
