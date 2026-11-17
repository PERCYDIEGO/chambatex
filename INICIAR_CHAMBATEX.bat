@echo off
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
.venv\Scripts\python.exe manage.py migrate --noinput
start "" http://127.0.0.1:8100
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8100
