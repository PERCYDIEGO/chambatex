$ws = (new-object -com shell.application).namespace(3)
$sf = $ws.parseName((gp env:USERPROFILE).Desktop)
$sc = $sf.createShortcut("D:\proyectos\chambatex\lanzar_panel.lnk")
$sc.TargetPath = "D:\proyectos\chambatex\lanzar_panel.ps1"
$sc.WorkingDirectory = "D:\proyectos\chambatex"
$sc.Save()
Write-Host "Shortcut creado exitosamente en el escritorio"