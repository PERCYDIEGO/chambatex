@echo off
rem Prueba publica desde esta PC: servidor waitress + Cloudflare Tunnel (link https temporal)
cd /d "%~dp0"
set DEBUG=false
set MODO_PRUEBA=true
set SERVIR_MEDIA=true
set PROXY_CONFIABLE=true
set SECURE_SSL_REDIRECT=false
set ALLOWED_HOSTS=127.0.0.1,localhost,.trycloudflare.com
set CSRF_TRUSTED_ORIGINS=https://*.trycloudflare.com
.venv\Scripts\python.exe manage.py migrate --noinput
.venv\Scripts\python.exe manage.py collectstatic --noinput
start "ChambaTex servidor" .venv\Scripts\python.exe -m waitress --listen=127.0.0.1:8100 --threads=8 config.wsgi:application
echo Busca abajo el link https://....trycloudflare.com y compartelo.
herramientas\cloudflared.exe tunnel --url http://127.0.0.1:8100
