"""Quita la metadata de procedencia (C2PA, XMP, EXIF, IPTC) antes de subir un archivo.

Facebook, Instagram y TikTok leen esa metadata y ponen solos la etiqueta
"Informacion de IA" / "Contenido generado por IA". Las imagenes hechas con
ChatGPT (gpt-image) y los archivos descargados desde Claude la traen.

El original NO se toca: se crea una copia limpia en la carpeta temporal de
Windows y se devuelve su ruta. Regla completa: D:\\proyectos\\hipertex\\.opencode\\METADATA_IA.md

IMPORTANTE: este archivo existe igual en hipertex-publicar y en
hipertex-publicador-unificado/core. Si cambias uno, copia el cambio al otro.
"""

from __future__ import annotations

import hashlib
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

CARPETA_LIMPIOS = Path(tempfile.gettempdir()) / "hipertex_limpios"

# PNG: solo se conservan los bloques que hacen falta para dibujar la imagen.
PNG_FIRMA = b"\x89PNG\r\n\x1a\n"
PNG_CONSERVAR = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"pHYs"}

# JPEG: APP1 = EXIF/XMP, APP11 = JUMBF (C2PA), APP13 = IPTC, COM = comentario.
JPEG_QUITAR = {0xE1, 0xEB, 0xED, 0xFE}

EXT_VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

# Textos largos a proposito: uno corto ("c2pa") puede aparecer por azar dentro de un video.
MARCAS_IA = (b"jumdc2pa", b"c2pa.", b"trainedAlgorithmicMedia", b"DigitalSourceType", b"claim_generator")


def tiene_marcas_ia(ruta: str | Path) -> bool:
    """True si el archivo trae alguna marca de procedencia que las redes leen."""
    datos = Path(ruta).read_bytes()
    return any(m in datos for m in MARCAS_IA)


def _png_limpio(datos: bytes) -> bytes:
    salida = [PNG_FIRMA]
    i = len(PNG_FIRMA)
    while i + 8 <= len(datos):
        largo, = struct.unpack(">I", datos[i:i + 4])
        tipo = datos[i + 4:i + 8]
        fin = i + 12 + largo
        if tipo in PNG_CONSERVAR:
            salida.append(datos[i:fin])
        i = fin
        if tipo == b"IEND":
            break
    return b"".join(salida)


def _jpeg_limpio(datos: bytes) -> bytes:
    salida = [datos[:2]]
    i = 2
    while i + 4 <= len(datos):
        if datos[i] != 0xFF:
            break
        marcador = datos[i + 1]
        if marcador == 0xDA:  # inicio de la imagen comprimida: se copia todo lo que sigue
            salida.append(datos[i:])
            return b"".join(salida)
        largo, = struct.unpack(">H", datos[i + 2:i + 4])
        if marcador not in JPEG_QUITAR:
            salida.append(datos[i:i + 2 + largo])
        i += 2 + largo
    return b"".join(salida)


def _video_limpio(origen: Path, destino: Path) -> None:
    # Re-empaqueta sin recodificar: misma calidad, sin cajas C2PA ni metadata.
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg no esta instalado: no se puede limpiar la metadata del video")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(origen), "-map", "0", "-c", "copy",
           "-map_metadata", "-1", "-map_chapters", "-1"]
    if destino.suffix.lower() in {".mp4", ".mov", ".m4v"}:
        cmd += ["-movflags", "+faststart"]
    r = subprocess.run(cmd + [str(destino)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg fallo al limpiar el video: {r.stderr[-300:]}")


def limpiar(ruta: str | Path) -> Path:
    """Devuelve la ruta de una copia sin metadata de procedencia, lista para subir."""
    origen = Path(ruta)
    datos = origen.read_bytes()
    huella = hashlib.sha1(datos).hexdigest()[:10]
    CARPETA_LIMPIOS.mkdir(parents=True, exist_ok=True)
    destino = CARPETA_LIMPIOS / f"{origen.stem}_{huella}{origen.suffix.lower()}"
    if destino.exists() and destino.stat().st_size > 0:
        return destino

    ext = origen.suffix.lower()
    if datos.startswith(PNG_FIRMA):
        destino.write_bytes(_png_limpio(datos))
    elif datos[:2] == b"\xff\xd8":
        destino.write_bytes(_jpeg_limpio(datos))
    elif ext in EXT_VIDEO:
        _video_limpio(origen, destino)
    else:
        raise RuntimeError(f"formato no soportado para limpiar metadata: {origen.name} (usa PNG, JPG o MP4)")

    if tiene_marcas_ia(destino):
        destino.unlink(missing_ok=True)
        raise RuntimeError(f"la copia de {origen.name} sigue con marcas de IA; no se sube")
    return destino


if __name__ == "__main__":
    import sys

    for arg in sys.argv[1:]:
        antes = tiene_marcas_ia(arg)
        limpio = limpiar(arg)
        print(f"{arg}\n  marcas IA antes: {'SI' if antes else 'no'} -> copia limpia: {limpio}")
