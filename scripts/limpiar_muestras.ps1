# 03-12-2026: borra cada día los videos de muestra subidos directo que nunca llegaron a un aviso (más de 24 h).
Set-Location D:\proyectos\chambatex
Get-Content .env.nube | % { if ($_ -match '^\s*([A-Z_]+)=(.*)$') { Set-Item "env:$($matches[1])" $matches[2].Trim('"') } }
$env:DATABASE_URL = "postgresql://postgres.$($env:PROD_REF):$($env:PROD_DB_PASSWORD)@$($env:PROD_POOLER):5432/postgres?sslmode=require"
$env:SUPABASE_URL = $env:PROD_SUPABASE_URL; $env:SUPABASE_SERVICE_KEY = $env:PROD_SUPABASE_SERVICE_KEY; $env:SUPABASE_BUCKET_PREFIJO = ""
$env:PYTHONUTF8 = '1'
& .\.venv\Scripts\python.exe manage.py limpiar_muestras *>> datos\limpiar_muestras.log
& .\.venv\Scripts\python.exe manage.py limpiar_verificaciones *>> datos\limpiar_muestras.log
