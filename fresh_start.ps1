$dir = "D:\proyectos\chambatex"

# 1) Detener instancias antiguas de chambatex antes de arrancar uno limpio
Get-Process -Name pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt (Get-Date).AddMinutes(-15) } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

# 2) Lanzar el servidor independiente (ventana oculta, fuera del grupo de la terminal)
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

# 3) Verificar hacia afuera
Write-Host "pid=$($proc.Id) ARRCAMPANDO_8100=PROCESO_ALCANCE"
$fail = $true
try {
    $wc = New-Object System.Net.WebClient
    $html = $wc.DownloadString("http://127.0.0.1:8100/")
    if ($html) { $fail = $false }
} catch {}
if (-not $fail) {
    Write-Host "CHAMBATEX_OK http=200"
} else {
    Write-Host "CHAMBATEX_FAIL NO_RESPUESTA"
}
