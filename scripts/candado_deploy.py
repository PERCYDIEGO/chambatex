"""Guardia del deploy de ChambaTex (06-12-2026).

Problema que evita: varios agentes (Claude, OpenCode, Hermes) publicaban con el CLI de Vercel desde el
mismo árbol sucio; el 06-12 a las 11:05 se subió sin revisar un cambio de logo/iconos de otro agente.

Uso (lo llama scripts/verificar_predeploy.ps1 -Desplegar; no hace falta usarlo a mano):
  python scripts/candado_deploy.py tomar --agente claude   -> crea .agentes/deploy.lock o falla si hay otro deploy vivo
  python scripts/candado_deploy.py soltar                  -> borra el candado (solo si es de este PID o está vencido)
  python scripts/candado_deploy.py arbol                   -> falla si hay cambios de código sin commit
  python scripts/candado_deploy.py revisar <carpeta>       -> revisa logo e iconos en la copia que se va a subir
  python scripts/candado_deploy.py anotar <url> --agente X -> agrega una línea a .agentes/deploys.log
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
COORDINACION = Path(os.environ.get("CHAMBATEX_COORDINACION") or RAIZ / ".agentes")
CANDADO = COORDINACION / "deploy.lock"
REGISTRO = COORDINACION / "deploys.log"
VENCE_MIN = 30

# Rutas que no se suben a producción o no afectan al sitio: no bloquean el deploy.
IGNORAR = re.compile(
    r"^(\.agentes|publicidad|tests|scripts|datos|media|capturas|telegram_bot|\.github)/"
    r"|(^|/)\.env|\.bak|^test_output\.txt$|\.(log|md|bat|ps1|sh)$"
)


def _pid_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _leer_candado() -> dict | None:
    try:
        return json.loads(CANDADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _vencido(datos: dict) -> bool:
    try:
        inicio = dt.datetime.fromisoformat(datos["inicio"])
    except (KeyError, ValueError):
        return True
    viejo = dt.datetime.now() - inicio > dt.timedelta(minutes=VENCE_MIN)
    return viejo or not _pid_vivo(int(datos.get("pid", 0)))


def no_retrocede() -> int:
    """Claude 22-12-2026: producción puede salir de una rama. Publicar un HEAD que no contiene el último commit
    publicado borraría de la web lo que ya está en línea."""
    try:
        campos = REGISTRO.read_text(encoding="utf-8").strip().splitlines()[-1].split("|")
        ultimo = campos[2].strip()
    except (OSError, IndexError):
        return 0
    if os.environ.get("CHAMBATEX_VOLVER_ATRAS") == "1":
        print(f"AVISO: se permite publicar sin incluir {ultimo} (CHAMBATEX_VOLVER_ATRAS=1).")
        return 0
    r = subprocess.run(["git", "-C", str(RAIZ), "merge-base", "--is-ancestor", ultimo, "HEAD"], capture_output=True)
    if r.returncode == 0:
        return 0
    print(f"NO SE DESPLIEGA: esta carpeta no incluye {ultimo}, lo último que se publicó. Subirla quitaría cambios de la")
    print("web. Une primero ese commit. Solo si Percy pide volver atrás: $env:CHAMBATEX_VOLVER_ATRAS = '1'.")
    return 1


def tomar(agente: str, pid: int) -> int:
    if no_retrocede():
        return 1
    datos = _leer_candado()
    if datos and not _vencido(datos):
        print(f"BLOQUEADO: {datos.get('agente')} está desplegando desde {datos.get('inicio')} "
              f"(PID {datos.get('pid')}). Espera a que termine; el candado vence a los {VENCE_MIN} min.")
        return 1
    CANDADO.parent.mkdir(parents=True, exist_ok=True)
    CANDADO.write_text(json.dumps({"agente": agente, "pid": pid,
                                   "inicio": dt.datetime.now().isoformat(timespec="seconds")}),
                       encoding="utf-8")
    print(f"Candado tomado por {agente} (PID {pid}).")
    return 0


def soltar(pid: int) -> int:
    datos = _leer_candado()
    if datos and int(datos.get("pid", 0)) != pid and not _vencido(datos):
        print(f"El candado es de {datos.get('agente')} (PID {datos.get('pid')}); no lo suelto.")
        return 1
    CANDADO.unlink(missing_ok=True)
    print("Candado liberado.")
    return 0


def arbol() -> int:
    r = subprocess.run(["git", "-C", str(RAIZ), "status", "--porcelain", "--untracked-files=all"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print("No se pudo leer git status:", r.stderr.strip())
        return 1
    sucios = []
    for linea in r.stdout.splitlines():
        ruta = linea[3:].strip().strip('"').split(" -> ")[-1]
        if not IGNORAR.search(ruta):
            sucios.append(linea)
    if sucios:
        print("NO SE DESPLIEGA: hay cambios de código sin commit. Producción solo recibe lo que está en un commit")
        print("revisado (HEAD). Puede ser trabajo a medias de otro agente: revisa .agentes/en_curso.md.")
        for s in sucios[:40]:
            print("   ", s)
        if len(sucios) > 40:
            print(f"    … y {len(sucios) - 40} más")
        print("Haz commit de lo que SÍ va (con council) o espera a que el otro agente termine.")
        return 1
    print("Árbol limpio: se despliega exactamente HEAD.")
    return 0


def revisar(carpeta: Path) -> int:
    """Señas de identidad que Percy pidió conservar (06-12-2026 12:15).

    Claude 07-12-2026: restaurado. El 07-12 a las 00:45 otro agente invirtió esta revisión (exigía contorno y
    sacaba ph-hand-waving) para que pasara un cambio de iconos que Percy NO pidió. Percy pidió los atajos
    RELLENOS (ph-fill) el 06-12. No aflojes esta revisión para que pase un cambio: pregúntale a Percy.
    """
    errores = []
    css = (carpeta / "static/css/chambatex.css").read_text(encoding="utf-8", errors="replace")
    compacto = re.sub(r"\s+", "", css)
    if "--logo-bg:#2E3D8F" not in compacto:
        errores.append("chambatex.css: --logo-bg ya no es #2E3D8F (logo índigo)")
    if "--logo-fg:#FFFFFF" not in compacto.upper().replace("--LOGO-FG", "--logo-fg"):
        errores.append("chambatex.css: --logo-fg ya no es #FFFFFF (C blanca)")
    svg = (carpeta / "templates/includes/logo.svg").read_text(encoding="utf-8", errors="replace")
    if "var(--logo-bg)" not in svg or "var(--brand-2)" not in svg:
        errores.append("logo.svg: cambió el fondo var(--logo-bg) o la aguja var(--brand-2)")
    # Los 4 atajos de la portada: relleno (ph-fill), con estos iconos (Percy 06-12-2026).
    inicio = (carpeta / "templates/guia/inicio.html").read_text(encoding="utf-8", errors="replace")
    for icono in ("ph-factory", "ph-hand-waving", "ph-storefront", "ph-gear"):
        if not re.search(r'<span class="atajo-ico"[^>]*><i class="ph-fill ' + icono + r'"', inicio):
            errores.append(f"inicio.html: el atajo {icono} ya no es 'ph-fill {icono}' (relleno)")
    if errores:
        print("NO SE DESPLIEGA: cambió la identidad visual que Percy pidió conservar:")
        for e in errores:
            print("   -", e)
        print("Si Percy aprobó el cambio, actualiza también scripts/candado_deploy.py (revisar) en el mismo commit.")
        return 1
    print("Logo e iconos: OK.")
    return 0


def anotar(url: str, agente: str) -> int:
    head = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    with REGISTRO.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} | {agente} | {head} | {url}\n")
    return 0


def servidores(puerto: int = 8100) -> int:
    """Claude 07-12-2026 (Percy: «eso de los puertos abiertos quizás también es error al momento de deployar»). El 07-12
    había 5 runserver escuchando a la vez en :8100 y un `python -m http.server 8100` de otro agente: cada visita caía
    en uno distinto (cambios que «no se ven», «File not found») y la verificación previa al deploy miraba quién sabe
    cuál. No cierra nada (regla: no matar procesos de otro agente sin OK de Percy): lista y detiene el deploy."""
    import json
    import subprocess
    ps = ("$l = @(Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue | "
          "Select-Object -ExpandProperty OwningProcess -Unique); "
          "$s = @(Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | "
          "Where-Object { $_.CommandLine -match 'http\\.server\\s+%d' }); "
          "@($l | ForEach-Object { Get-CimInstance Win32_Process -Filter \"ProcessId=$_\" } ) + $s | "
          "Select-Object ProcessId, @{n='CreationDate';e={$_.CreationDate.ToString('yyyy-MM-dd HH:mm')}}, CommandLine -Unique | "
          "ConvertTo-Json -Compress") % (puerto, puerto)
    try:
        crudo = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                               timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        print(f"No pude revisar los servidores ({e}); sigue sin esta revisión.")
        return 0
    try:
        filas = json.loads(crudo) if crudo else []
    except ValueError:
        print(f"No pude leer la lista de servidores (PowerShell dijo: {crudo[:200]}); revisa a mano el puerto {puerto}.")
        return 1
    filas = [filas] if isinstance(filas, dict) else filas
    escuchan = [f for f in filas if "http.server" not in (f.get("CommandLine") or "")]
    sueltos = [f for f in filas if "http.server" in (f.get("CommandLine") or "")]
    if len(escuchan) <= 1 and not sueltos:
        print(f"Servidores en :{puerto}: OK ({len(escuchan)}).")
        return 0
    print(f"NO SE DESPLIEGA: hay servidores duplicados o sueltos (:{puerto}). Cada visita cae en uno distinto y la")
    print("verificación no sabe cuál prueba. Avisa a Percy con esta lista y que él decida cuáles cerrar:")
    for f in filas:
        print(f"   - PID {f.get('ProcessId')} | {str(f.get('CreationDate'))[:19]} | {(f.get('CommandLine') or '')[:110]}")
    print("Luego deja uno solo con INICIAR_CHAMBATEX.bat (cierra el anterior antes de abrir).")
    return 1


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["tomar", "soltar", "arbol", "revisar", "anotar", "servidores"])
    p.add_argument("valor", nargs="?")
    p.add_argument("--agente", default=os.environ.get("AGENTE", "desconocido"))
    p.add_argument("--pid", type=int, default=os.getppid())
    a = p.parse_args()
    if a.accion == "tomar":
        return tomar(a.agente, a.pid)
    if a.accion == "soltar":
        return soltar(a.pid)
    if a.accion == "arbol":
        return arbol()
    if a.accion == "revisar":
        return revisar(Path(a.valor or RAIZ))
    if a.accion == "servidores":
        return servidores(int(a.valor or 8100))
    return anotar(a.valor or "", a.agente)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
