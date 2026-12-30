$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut("$env:USERPROFILE\Desktop\ChambaTex_Panel.lnk")
$shortcut.TargetPath = "D:\proyectos\chambatex\lanzar_panel.ps1"
$shortcut.WorkingDirectory = "D:\proyectos\chambatex"
$shortcut.IconLocation = "D:\proyectos\chambatex\.venv\Scripts\python.exe"
$shortcut.Save()
Write-Host "Acceso directo creado en el escritorio", "Green"
Write-Host "Nombre: Cham baTex_Panel.lnk"
Write-Host "Apunta a: lanzar_panel.ps1"