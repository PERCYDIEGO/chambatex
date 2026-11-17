$base = "D:\proyectos\chambatex"
$python = Join-Path $base ".venv\Scripts\python.exe"
$manage = Join-Path $base "manage.py"
$log = Join-Path $base "datos\chambatex-8100.log"

$arg = "manage.py runserver 127.0.0.1:8100 --noreload"
$s = Start-Process -FilePath $python -ArgumentList $arg -WindowStyle Hidden -PassThru
Write-Output "SPAWNED PID=$($s.Id)"
