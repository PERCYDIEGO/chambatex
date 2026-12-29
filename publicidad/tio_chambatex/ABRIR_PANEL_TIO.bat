@echo off
rem Abre el panel del Tio ChambaTex (cierra solo el panel anterior).
cd /d "%~dp0"
start "" pythonw tio.py panel
