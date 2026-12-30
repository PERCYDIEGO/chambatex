"""Abre Chrome con el perfil ChambaTexFacebook para publicar en Facebook.

Uso: python abrir_sesion_facebook.py
Si ya hay Chrome con CDP en 9285, no hace nada. Si no, abre uno nuevo.
"""
import hashlib
import os
import subprocess
import sys
import time
import urllib.request
import json
from pathlib import Path

# Mismo cálculo que el monitor SC para fb-001
CDP_BASE = 9222
numero = int(hashlib.sha256('fb-001'.encode()).hexdigest()[:6], 16)
PUERTO_CDP = CDP_BASE + numero % 500

PERFIL_CAMBATEX = Path(os.environ.get("CHAMBATEX_FB_PROFILE") or Path("C:/Users/percy/AppData/Local/ChambaTexFacebook"))
CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]

def chrome_escuchando(puerto: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/json/version", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False

def buscar_chrome() -> str | None:
    for ruta in CHROME_PATHS:
        if Path(ruta).exists():
            return ruta
    return None

def main() -> int:
    if chrome_escuchando(PUERTO_CDP):
        print(f"OK: Chrome ya escuchando en puerto {PUERTO_CDP} con la sesión de fb-001")
        return 0

    if PERFIL_CAMBATEX.exists():
        print(f"Perfil: {PERFIL_CAMBATEX}")
    else:
        print(f"[AVISO] El perfil no existe todavía: {PERFIL_CAMBATEX}")
        print(f"        Créalo o lanza Facebook una vez con tu propia sesión para crear la carpeta.")
        print(f"        Usa también: python abrir_sesion_facebook.py --crear")

    chrome = buscar_chrome()
    if not chrome:
        print("[ERROR] No encontré Google Chrome en esta PC.")
        return 1

    banderas = (getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    args = [
        chrome,
        f"--user-data-dir={PERFIL_CAMBATEX}",
        "--no-first-run",
        "--no-default-browser-check",
        f"--remote-debugging-port={PUERTO_CDP}",
        "--remote-allow-origins=*",
        "--new-window",
        "https://www.facebook.com/",
    ]
    print(f"Abriendo Chrome con CDP {PUERTO_CDP}...")
    subprocess.Popen(args, creationflags=banderas, close_fds=True)

    # Espera a que el puerto responda (max 15 seg)
    for _ in range(30):
        time.sleep(0.5)
        if chrome_escuchando(PUERTO_CDP):
            print(f"OK: Chrome listo con CDP {PUERTO_CDP}")
            print(f"    Abre Facebook y inicia sesión si hace falta.")
            print(f"    ChambaTex conectará automáticamente en el próximo lanzamiento.")
            return 0

    print(f"[AVISO] El puerto {PUERTO_CDP} aún no responde. Verifica que Chrome lo haya abierto.")
    print(f"        Prueba manual: chrome.exe --user-data-dir=\"{PERFIL_CAMBATEX}\" --remote-debugging-port={PUERTO_CDP}")
    return 1

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}")
        raise SystemExit(2)