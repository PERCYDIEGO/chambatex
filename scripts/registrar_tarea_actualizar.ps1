# Crea (o rehace) la tarea «ChambaTex - actualizar leads»: corre vigilar_actualizacion.ps1 cada 5 minutos (01-12-2026; antes 10)
# mientras la sesión de Percy está abierta. Correr una vez: powershell -ExecutionPolicy Bypass -File registrar_tarea_actualizar.ps1
$script = Join-Path $PSScriptRoot "vigilar_actualizacion.ps1"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$inicio = (Get-Date).Date.AddMinutes([math]::Ceiling((Get-Date).TimeOfDay.TotalMinutes / 5) * 5)
$disparador = New-ScheduledTaskTrigger -Once -At $inicio -RepetitionInterval (New-TimeSpan -Minutes 5)
$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "ChambaTex - actualizar leads" -Action $accion -Trigger $disparador -Settings $ajustes `
    -Description "Sube a www.chambatex.pe los leads nuevos del buscador de Hipertex (cada cuánto: Telegram ⏱️ Frecuencia o el admin; o al pedirlo a mano)" -Force
