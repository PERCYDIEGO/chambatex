"""Lectura/escritura segura de los JSON compartidos (grupos, candidatos, config).

Varios procesos tocan los mismos archivos: publicar.py (tandas de horas),
unirse_grupos.py, buscar_grupos*.py y Hipertex Central. Para no perder cambios:
  - escribir es atomico (archivo temporal + os.replace): nunca queda un JSON a medias
  - leer un JSON roto lanza ArchivoOcupado en vez de devolver {} (y luego pisar todo)
  - actualizar() hace leer-modificar-escribir bajo un candado entre procesos
"""

from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path


class ArchivoOcupado(RuntimeError):
    """El archivo existe pero no se pudo leer (otro proceso lo esta escribiendo)."""


@contextmanager
def candado(ruta: Path, espera: float = 15.0):
    """Candado entre procesos: un archivo .lock creado en exclusiva."""
    lock = Path(str(ruta) + ".lock")
    limite = time.time() + espera
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            # candado huerfano (proceso muerto): se libera a los 60 s
            try:
                if time.time() - lock.stat().st_mtime > 60:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() > limite:
                raise ArchivoOcupado(f"{ruta.name} esta ocupado por otro proceso, reintenta")
            time.sleep(0.15)
    try:
        yield
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def leer(ruta: Path, defecto=None):
    """Lee JSON. Si no existe devuelve `defecto`; si existe y esta roto, reintenta y luego falla."""
    if not ruta.exists():
        return {} if defecto is None else defecto
    for _ in range(5):
        try:
            with ruta.open("r", encoding="utf-8-sig") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            time.sleep(0.2)
    raise ArchivoOcupado(f"No se pudo leer {ruta.name}")


def escribir(ruta: Path, datos) -> None:
    tmp = ruta.with_name(f".{ruta.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    for _ in range(10):
        try:
            os.replace(tmp, ruta)
            return
        except PermissionError:  # Windows: otro proceso lo tiene abierto un instante
            time.sleep(0.2)
    os.replace(tmp, ruta)


def actualizar(ruta: Path, cambio, defecto=None):
    """Lee el archivo actual, aplica cambio(datos) y lo guarda, todo bajo candado."""
    with candado(ruta):
        datos = leer(ruta, defecto)
        resultado = cambio(datos)
        escribir(ruta, datos)
        return resultado
