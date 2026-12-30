$ErrorActionPreference = 'Stop'

$base = Split-Path -Parent $PSScriptRoot
$pyw = Join-Path $base ".venv\Scripts\pythonw.exe"
$script = Join-Path $PSScriptRoot "bot.py"
$tareaBot = "ChambaTex - Telegram"
$tareaVigilante = "ChambaTex - vigilar bot Telegram"
$accion = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`"" -WorkingDirectory $PSScriptRoot
$inicio = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$repeticion = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable -DontStopOnIdleEnd
Register-ScheduledTask -TaskName $tareaBot -Action $accion -Trigger @($inicio, $repeticion) -Settings $ajustes -Description "Bot de ChambaTex para Telegram" -Force | Out-Null
Enable-ScheduledTask -TaskName $tareaBot -TaskPath '\' | Out-Null
Start-ScheduledTask -TaskName $tareaBot -TaskPath '\'

$vigilante = Join-Path $base "scripts\vigilar_bot_telegram.ps1"
$powershell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$accionVigilante = New-ScheduledTaskAction -Execute $powershell -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$vigilante`"" -WorkingDirectory $base
$ajustesVigilante = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $tareaVigilante -Action $accionVigilante -Trigger $repeticion -Settings $ajustesVigilante -Description "Vigila el latido del bot de ChambaTex" -Force | Out-Null
Enable-ScheduledTask -TaskName $tareaVigilante -TaskPath '\' | Out-Null

"Tarea ChambaTex - Telegram iniciada y vigilante registrado."
