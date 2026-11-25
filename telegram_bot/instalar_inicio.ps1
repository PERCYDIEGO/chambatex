$pyw = Join-Path $PSScriptRoot "..\.venv\Scripts\pythonw.exe"
$script = Join-Path $PSScriptRoot "bot.py"
$accion = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`"" -WorkingDirectory $PSScriptRoot
$inicio = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "ChambaTex - Telegram" -Action $accion -Trigger $inicio -Settings $ajustes -Description "Bot @Chambatex_percy_bot: instrucciones para ChambaTex desde Telegram" -Force | Out-Null
Start-ScheduledTask -TaskName "ChambaTex - Telegram"
"Tarea ChambaTex - Telegram registrada e iniciada."
