$dir = "D:\proyectos\chambatex"
$venv = "$dir\.venv\Scripts\pythonw.exe"
$arg = "manage.py runserver 127.0.0.1:8100 --noreload"

Get-Process -Name "pythonw" -ErrorAction SilentlyContinue | ForEach-Object {
    $p = $_
    try { $p.Kill(); Start-Sleep -Milliseconds 500 } catch {}
}
Start-Sleep -Seconds 1

$si = New-Object System.Diagnostics.ProcessStartInfo
$si.FileName = $venv
$si.Arguments = $arg
$si.WorkingDirectory = $dir
$si.CreateNoWindow = $true
$si.UseShellExecute = $false
$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $si
$proc.Start() | Out-Null

Start-Sleep -Seconds 7
$fail = $true
try {
    $wc = New-Object System.Net.WebClient
    $html = $wc.DownloadString("http://127.0.0.1:8100/")
    if ($html) { $fail = $false }
} catch {}
if (-not $fail) {
    Write-Host "CHAMBATEX_OK pid=$($proc.Id) http=200"
} else {
    Write-Host "CHAMBATEX_FAIL pid=$($proc.Id)"
}
