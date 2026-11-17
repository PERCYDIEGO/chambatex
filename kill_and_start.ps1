$dir = "D:\proyectos\chambatex"
$port = 8100

# 1) Matar lo que esté usando el puerto 8100 (su proceso dueño)
$conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($conn) {
    $ownerPid = $conn.OwningProcess
    Write-Host "Puerto $port ocupado por pid=$ownerPid"
    Get-Process -Id $ownerPid -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2

# 2) Asegurar que no haya ni python ni pythonw de chambatex
Get-Process -Name pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt (Get-Date).AddMinutes(-15) } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 1

# 3) Lanzar el servidor (pythonw, ventana oculta, independiente)
$venv = "$dir\.venv\Scripts\pythonw.exe"
$arg = "manage.py runserver 127.0.0.1:8100 --noreload"
$si = New-Object System.Diagnostics.ProcessStartInfo
$si.FileName = $venv
$si.Arguments = $arg
$si.WorkingDirectory = $dir
$si.CreateNoWindow = $true
$si.UseShellExecute = $false
$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $si
$proc.Start() | Out-Null

Start-Sleep -Seconds 8

# 4) Verificar hacia afuera
$fail = $true
try {
    $wc = New-Object System.Net.WebClient
    $html = $wc.DownloadString("http://127.0.0.1:8100/")
    if ($html) { $fail = $false }
} catch {}
if (-not $fail) {
    Write-Host "CHAMBATEX_OK pid=$($proc.Id) http=200"
} else {
    Write-Host "CHAMBATEX_FAIL no responde"
}
