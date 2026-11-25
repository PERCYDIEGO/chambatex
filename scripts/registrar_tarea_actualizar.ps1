# Crea (o rehace) la tarea «ChambaTex - actualizar leads»: corre vigilar_actualizacion.ps1 cada 10 minutos
# mientras la sesión de Percy está abierta. Correr una vez: powershell -ExecutionPolicy Bypass -File registrar_tarea_actualizar.ps1
$script = Join-Path $PSScriptRoot "vigilar_actualizacion.ps1"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$inicio = (Get-Date).Date.AddMinutes([math]::Ceiling((Get-Date).TimeOfDay.TotalMinutes / 10) * 10)
$disparador = New-ScheduledTaskTrigger -Once -At $inicio -RepetitionInterval (New-TimeSpan -Minutes 10)
$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "ChambaTex - actualizar leads" -Action $accion -Trigger $disparador -Settings $ajustes `
    -Description "Sube a chambatex.vercel.app los leads nuevos del buscador de Hipertex (cada 3 h o al apretar «Actualizar ahora» en el admin)" -Force
