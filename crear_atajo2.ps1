$source = "D:\proyectos\chambatex\lanzar_panel.ps1"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut("$env:USERPROFILE\Desktop\Lanzar Panel Chambatex.lnk")
$shortcut.TargetPath = $source
$shortcut.WorkingDirectory = "D:\proyectos\chambatex"
$shortcut.IconLocation = "D:\proyectos\chambatex\.venv\Scripts\python.exe"
$shortcut.Save()
Write-Host "Shortcut creado en el escritorio", "Green"