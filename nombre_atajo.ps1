$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut("$env:USERPROFILE\Desktop\Sistema Leads Panel.lnk")
$shortcut.TargetPath = "D:\proyectos\chambatex\lanzar_panel_sistema.bat"
$shortcut.WorkingDirectory = "D:\proyectos\chambatex"
$shortcut.IconLocation = "C:\Windows\System32\explorer.exe,15"
$shortcut.Save()
Write-Host "Acceso directo creado: $env:USERPROFILE\Desktop\Sistema Leads Panel.lnk", "Green"