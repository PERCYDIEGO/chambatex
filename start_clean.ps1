$dir = "D:\proyectos\chambatex"
$port = 8100

# 1) Detener todo lo que levante (el dueño del puerto o cualquier python de chambaTex)
$conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($conn) {
    $p = $conn.OwningProcess
    Write-Host "OWNER_PID_BEFORE=$p"
    Get-Process -Id $p -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2
Get-Process -Name pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt (Get-Date).AddMinutes(-15) } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 1

# 2) Lanzar el servidor, la consola oculta (python.exe, no pythonw)
$venv = "$dir\.venv\Scripts\python.exe"
$si = New-Object System.Diagnostics.ProcessStartInfo
$si.FileName = $venv
$si.Arguments = "manage.py runserver 127.0.0.1:8100 --noreload"
$si.WorkingDirectory = $dir
$si.CreateNoWindow = $true
$si.UseShellExecute = $false
$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $si
$proc.Start() | Out-Null
Write-Host "LAUNCHED_PID=$($proc.Id)"

# 3) Esperar y verificar después de un tiempo de arranque
Start-Sleep -Seconds 10
Write-Host "AFTER_10S_PROG_RUNNING=$($proc.WaitForExit(1))"

$fail = $true
try {
    $wc = New-Object System.Net.WebClient
    $html = $wc.DownloadString("http://127.0.0.1:8100/")
    if ($html) { $fail = $false }
} catch {}
if (-not $fail) {
    Write-Host "HOMEPAGE=http=200"
} else {
    Write-Host "HOMEPAGE=NO_RESPUESTA"
}
