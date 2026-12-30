from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

CACHE_DIRS = ("Cache", "Code Cache", "GPUCache", "DawnWebGPUCache", "Crashpad")
CACHE_MIN_MB = 100
CACHE_MAX_BYTES = 50 * 1024 * 1024
BLOQUEOS = ("lockfile", "SingletonLock")
COMANDO_PROCESOS = (
    "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
    "Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress"
)


def _normalizar(valor: str) -> str:
    return os.path.normcase(str(Path(valor).resolve()))


RAIZ_PROYECTOS = Path(__file__).resolve().parent.parent


def _procesos() -> list[dict]:
    try:
        salida = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", COMANDO_PROCESOS],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if salida.returncode != 0 or not salida.stdout.strip():
            return []
        datos = json.loads(salida.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    if isinstance(datos, dict):
        return [datos]
    return datos


def perfil_del_proceso(proc: dict) -> str:
    coincidencia = re.search(r'--user-data-dir=(?:"([^"]+)"|([^ ]+))', proc.get("CommandLine") or "")
    if not coincidencia:
        return ""
    return coincidencia.group(1) or coincidencia.group(2)


def procesos_del_perfil(perfil: Path) -> list[dict]:
    objetivo = _normalizar(perfil)
    encontrados = []
    for proc in _procesos():
        valor = perfil_del_proceso(proc)
        if not valor:
            continue
        try:
            if _normalizar(valor) == objetivo:
                encontrados.append(proc)
        except OSError:
            continue
    return encontrados


def cerrar_chromes_del_perfil(perfil: Path) -> int:
    procesos = procesos_del_perfil(perfil)
    if not procesos:
        return 0
    ids = {int(p["ProcessId"]) for p in procesos if str(p.get("ProcessId", "")).isdigit()}
    raices = {
        int(p["ProcessId"])
        for p in procesos
        if str(p.get("ProcessId", "")).isdigit()
        and (
            not str(p.get("ParentProcessId", "")).isdigit()
            or int(p["ParentProcessId"]) not in ids
        )
    } or ids
    for pid in sorted(raices):
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    fin = time.time() + 10
    while time.time() < fin and procesos_del_perfil(perfil):
        time.sleep(0.2)
    return len(raices)


def _pid_vivo(pid: int) -> bool:
    try:
        salida = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                                timeout=10, check=False)
        return str(pid) in salida.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def cerrar_huerfanos() -> int:
    procesos = _procesos()
    if not procesos:
        return 0
    por_pid = {}
    for proc in procesos:
        if str(proc.get("ProcessId", "")).isdigit():
            por_pid[int(proc["ProcessId"])] = proc
    raices = set()
    for pid, proc in por_pid.items():
        texto = str(proc.get("CommandLine") or "")
        if "ms-playwright" not in texto.lower().replace("\\", "/"):
            continue
        perfil = perfil_del_proceso(proc)
        if not perfil:
            continue
        try:
            raiz = _normalizar(RAIZ_PROYECTOS)
            destino = _normalizar(perfil)
            if destino != raiz and not destino.startswith(raiz + os.sep):
                continue
        except OSError:
            continue
        padre = str(proc.get("ParentProcessId", ""))
        if not padre.isdigit() or int(padre) in por_pid or _pid_vivo(int(padre)):
            continue
        raices.add(pid)
    for pid in sorted(raices):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True,
                       timeout=15, check=False)
    return len(raices)


def esperar_lock(perfil: Path, segundos: float = 5.0) -> bool:
    fin = time.time() + segundos
    while True:
        if not any((perfil / nombre).exists() for nombre in BLOQUEOS):
            return True
        if time.time() >= fin:
            return False
        time.sleep(0.1)


def limpiar_cache(perfil: Path) -> int:
    if not perfil.exists() or not esperar_lock(perfil):
        return 0
    carpetas = [base / nombre for base in (perfil, perfil / "Default") for nombre in CACHE_DIRS]
    carpetas = [c for c in carpetas if c.is_dir()]
    total = 0
    for carpeta in carpetas:
        for archivo in carpeta.rglob("*"):
            if archivo.is_file():
                try:
                    total += archivo.stat().st_size
                except OSError:
                    pass
    if total < CACHE_MIN_MB * 1024 * 1024:
        return 0
    for carpeta in carpetas:
        shutil.rmtree(carpeta, ignore_errors=True)
    return total


def limpiar_temporales(dias: int = 1) -> int:
    base = Path(tempfile.gettempdir())
    limite = time.time() - max(0, dias) * 86400
    borrados = 0
    for patron in ("playwright-artifacts-*", "playwright_chromiumdev_profile-*", "scoped_dir*"):
        for ruta in base.glob(patron):
            try:
                if ruta.is_dir() and ruta.stat().st_mtime < limite:
                    shutil.rmtree(ruta, ignore_errors=True)
                    borrados += 1
            except OSError:
                continue
    return borrados


def preparar_perfil(perfil: Path) -> tuple[int, int]:
    perfil.mkdir(parents=True, exist_ok=True)
    cerrar_huerfanos()
    cerrados = cerrar_chromes_del_perfil(perfil)
    if procesos_del_perfil(perfil):
        raise RuntimeError(f"Quedó un Chrome abierto usando '{perfil}'; no lanzo otro para no duplicar ventanas.")
    if not esperar_lock(perfil, segundos=2) and not procesos_del_perfil(perfil):
        for nombre in BLOQUEOS:
            try:
                (perfil / nombre).unlink()
            except OSError:
                pass
    if not esperar_lock(perfil, segundos=1):
        raise RuntimeError(f"El perfil '{perfil}' sigue bloqueado; no lanzo otro navegador.")
    liberado = limpiar_cache(perfil)
    temporales = limpiar_temporales()
    partes = []
    if cerrados:
        partes.append(f"{cerrados} Chrome cerrado(s)")
    if liberado:
        partes.append(f"{liberado / 1024 / 1024:.0f} MB de caché")
    if temporales:
        partes.append(f"{temporales} temporales")
    if partes:
        print(f"  [perfil] {perfil.name}: {', '.join(partes)}")
    return cerrados, liberado
