"""Entrada compatible para la sincronización existente."""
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
    fuente = Path(__file__).stem.removeprefix("exportar_")
    proyecto = raiz.parent / fuente
    return exportar_leads.main(defaults={
        "avisos-jsonl": proyecto / f"{fuente}-avisos" / "datos" / "avisos.jsonl",
        "directorio-modulo": proyecto / f"{fuente}-central" / "directorio.py",
        "salida": raiz / "datos" / f"{fuente}.json",
    })


if __name__ == "__main__":
    main()
