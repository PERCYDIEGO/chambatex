# Crea (o rehace) la tarea «ChambaTex - avisos al celular»: corre avisar_novedades.ps1 cada hora a los :05, de 8:05 a 21:05.
# Correr una vez: powershell -ExecutionPolicy Bypass -File registrar_tarea_avisos.ps1
$script = Join-Path $PSScriptRoot "avisar_novedades.ps1"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$disparador = New-ScheduledTaskTrigger -Daily -At "08:05"
$disparador.Repetition = (New-ScheduledTaskTrigger -Once -At "08:05" -RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Hours 13)).Repetition
$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "ChambaTex - avisos al celular" -Action $accion -Trigger $disparador -Settings $ajustes `
    -Description "Avisa al celular (Web Push) a quien tenga novedades en «Para ti» de www.chambatex.pe" -Force
