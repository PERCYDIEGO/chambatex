$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut("$env:USERPROFILE\Desktop\Sistema Panel Leads.lnk")
$shortcut.TargetPath = "D:\proyectos\chambatex\lanzar_panel_generico.bat"
$shortcut.WorkingDirectory = "D:\proyectos\chambatex"
$shortcut.IconLocation = "C:\Windows\System32\system.dll,3"
$shortcut.Save()
Write-Host "Shortcut creado: $env:USERPROFILE\Desktop\Sistema Panel Leads.lnk", "Green"