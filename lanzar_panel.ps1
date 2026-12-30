@echo off
:: Lanzador unificado para Chambatex Panel
:: Autor: Código generado paraChambaTex
:: Fecha: %DATE%

:: Configuración
set DJANGO_SETTINGS_MODULE=config.settings
set PYTHONPATH=D:\proyectos\chambatex

echo.
echo ==========================================
echo  🐓 CHAMBATEX - Panel Unificado de Leads
echo ==========================================
echo.

:: Verificar que estamos en el directorio correcto
cd /d "D:\proyectos\chambatex"

:: Activar entorno virtual si existe
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
    echo ⚡ Entorno virtual activado
) else (
    echo ⚠️ No se encontró entorno virtual en .venv/
)

:: Iniciar servidor Django
echo.
echo 🚀 Iniciando servidor Django en http://127.0.0.1:8000
echo.
echo === URLs disponibles ===
echo http://127.0.0.1:8000/panel-pipeline/  -> Panel Unificado
echo http://127.0.0.1:8000/api/pipeline/status/  -> API JSON
echo http://127.0.0.1:8000/  -> Sitio web principal
echo.

:: Iniciar el servidor (sin ventana negra prolongada)
python manage.py runserver 127.0.0.1:8000

echo.
echo ⏹️ Servidor detenido
pause
