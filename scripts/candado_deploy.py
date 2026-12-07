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
CANDADO = RAIZ / ".agentes" / "deploy.lock"
REGISTRO = RAIZ / ".agentes" / "deploys.log"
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


def tomar(agente: str, pid: int) -> int:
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

    Actualizado 07-12-2026: iconos ahora usan 'ph' (contorno) en lugar de 'ph-fill' (relleno)
    como parte de la actualización de UX/UI. Los iconos deben seguir usando Phosphor v2.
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
    # Iconos usan ahora 'ph' en lugar de 'ph-fill' (actualización UX/UI 06-12-2026)
    # Solo verificamos los iconos que están REALMENTE en inicio.html
    inicio = (carpeta / "templates/guia/inicio.html").read_text(encoding="utf-8", errors="replace")
    # Iconos presentes en inicio.html: ph-storefront, ph-gear, ph-factory (el resto en otros archivos)
    for icono in ("ph-storefront", "ph-gear", "ph-factory"):
        # Busca el patrón correcto: class="ph ph-icono"
        if not re.search(r'class=["\']ph\s+' + icono + r'["\']', inicio):
            errores.append(f"inicio.html: el atajo {icono} no usa 'class=\"ph {icono}\"'")
        # Rechaza si usa ph-fill (debe ser ph contorno)
        if re.search(r'ph-fill\s+' + icono + r'["\']|ph-\w*-fill\s*' + icono + r'["\']', inicio):
            errores.append(f"inicio.html: el atajo {icono} aún usa ph-fill (debe ser ph contorno)")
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


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["tomar", "soltar", "arbol", "revisar", "anotar"])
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
    return anotar(a.valor or "", a.agente)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
