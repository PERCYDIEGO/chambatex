# Crea (o rehace) la tarea diaria de recordatorios de resena.
# Correr una vez: powershell -ExecutionPolicy Bypass -File registrar_tarea_recordatorios.ps1
$script = Join-Path $PSScriptRoot "recordatorios_resena.ps1"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$disparador = New-ScheduledTaskTrigger -Daily -At "08:00"
$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "ChambaTex - recordatorios de resena" -Action $accion -Trigger $disparador -Settings $ajustes `
    -Description "Avisa en el chat de ChambaTex las resenas pendientes de tratos cerrados (diario 08:00)" -Force
