$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut("$env:USERPROFILE\Desktop\Lanzar_ChambaTex.lnk")
$shortcut.TargetPath = "D:\proyectos\chambatex\lanzar_panel.bat"
$shortcut.WorkingDirectory = "D:\proyectos\chambatex"
$shortcut.IconLocation = "C:\Windows\System32\cmd.exe,6"
$shortcut.Save()
Write-Host "Shortcut creado en: $env:USERPROFILE\Desktop\Lanzar_ChambaTex.lnk"