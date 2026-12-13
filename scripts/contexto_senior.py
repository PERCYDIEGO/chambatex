import os
from pathlib import Path

# Archivos clave que definen la arquitectura y despliegue de ChambaTex
ARCHIVOS_CLAVE = [
    ".agentes/bitacora.md",
    ".agentes/en_curso.md",
    "scripts/verificar_predeploy.ps1",
    "DEPLOY_PRODUCCION.bat",
    "telegram_bot/bot.py",
    "avisos/models.py",
    "directorio/models.py",
    "avisos/views.py",
    "config/settings.py",
    "static/css/denim.css"
]

def obtener_contexto():
    contexto = ["# CONTEXTO SENIOR DE CHAMBATEX\n"]
    for path in ARCHIVOS_CLAVE:
        p = Path(path)
        if p.exists():
            contexto.append(f"## {path}\n```\n{p.read_text(encoding='utf-8')[:5000]}\n```\n")
    return "\n".join(contexto)

if __name__ == "__main__":
    print(obtener_contexto())
