"""Exportador genérico: lee las rutas del monitor y no nombra ninguna cuenta."""
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import exportar_leads
finally:
    sys.path.pop(0)


def __getattr__(nombre):
    return getattr(exportar_leads, nombre)


def main():
    raiz = Path(__file__).resolve().parent.parent
    monitor = raiz.parent / "monitor-scraping"
    registroPath = monitor / "datos" / "registro_cuentas.json"
    salida = "fuentes.json"
    try:
        with open(registroPath, encoding="utf-8") as f:
            registro = json.load(f)
        salida = (registro.get("config", {}) or {}).get("exportador", {}).get("salida", salida)
    except (OSError, ValueError):
        pass
    spec = importlib.util.spec_from_file_location("config_monitor_exportacion", monitor / "config_monitor.py")
    configuracion = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(configuracion)
    rutas = configuracion.rutas()
    return exportar_leads.main(defaults={
        "avisos-jsonl": rutas["avisos"],
        "directorio-modulo": monitor / "directorio_exportacion.py",
        "miniaturas-dir": rutas["cache_fotos"],
        "config-avisos": rutas["lecturas"] / "config.json",
        "proveedores-dir": monitor,
        "salida": raiz / "datos" / salida,
    })


if __name__ == "__main__":
    main()
