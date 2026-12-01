# Claude 28-11-2026: video v4 a WhatsApp y luego Facebook, en un solo proceso que se cierra al terminar.
$py = "D:\proyectos\hipertex\hipertex-publicar\.venv\Scripts\python.exe"
$l = "D:\proyectos\chambatex\publicidad\lanzar_video_leads.py"
$log = "D:\proyectos\chambatex\publicidad\logs\v4_$(Get-Date -Format HHmm).out"
Set-Location "D:\proyectos\hipertex\hipertex-publicar"
$env:PYTHONIOENCODING = "utf-8"
& $py -u $l forzar_wa chambatex-video-leads-v4.json *>> $log
& $py -u $l forzar_fb chambatex-video-leads-v4.json *>> $log
"FIN $(Get-Date -Format 'HH:mm')" | Out-File -Append -Encoding utf8 $log
