$proc = Start-Process -FilePath "D:\proyectos\chambatex\.venv\Scripts\python.exe" -ArgumentList "manage.py runserver 127.0.0.1:8100 --noreload" -WorkingDirectory "D:\proyectos\chambatex" -WindowStyle Hidden -PassThru
Start-Sleep 2
if ($proc.HasExited) { Write-Host "FAILED exitedcode=$($proc.ExitCode)" -ForegroundColor Red } else { Write-Host "LAUNCHED pid=$($proc.Id) still running" -ForegroundColor Green }
