# Crea (o rehace) la tarea «ChambaTex - avisos al celular»: corre enviar_novedades.ps1 cada hora de 8 a 21 h.
# Correr una vez: powershell -ExecutionPolicy Bypass -File scripts\registrar_tarea_novedades.ps1
$script = Join-Path $PSScriptRoot "enviar_novedades.ps1"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""

# Diaria a las 8:00 que se repite cada hora durante 13 h (8:00 a 21:00; el comando además corta después de las 21).
$disparador = New-ScheduledTaskTrigger -Daily -At "08:00"
$disparador.Repetition = (New-ScheduledTaskTrigger -Once -At "08:00" `
    -RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Hours 13)).Repetition

$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName "ChambaTex - avisos al celular" -Action $accion -Trigger $disparador -Settings $ajustes `
    -Description "Avisa al celular (Web Push) las novedades de «Para ti», cada hora de 8 a 21 h, contra la base de www.chambatex.pe" -Force
