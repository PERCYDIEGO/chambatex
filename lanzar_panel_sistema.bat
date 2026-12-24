@echo off
cd /d D:\proyectos\chambatex
set DJANGO_SETTINGS_MODULE=config.settings
call .venv\Scripts\activate.bat 2>nul
python manage.py runserver 127.0.0.1:8000