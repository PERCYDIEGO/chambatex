"""Limpia las fotos de anuncios antes de publicarlas en ChambaTex (Percy 18-11-2026, opción «recortar»).

Muchas fotos del buscador de Hipertex son capturas de un post de Facebook: arriba se ve el nombre y la foto
de quien publicó y abajo los comentarios de otras personas. Con el OCR de Windows (el mismo que usa Hipertex,
sin instalar nada) se ubica cada línea de texto y:
  1. se recorta la cabecera (nombre del autor + «22 min ·», «Seguir»),
  2. se recorta desde la barra de reacciones / comentarios hacia abajo,
  3. se difuminan los números de celular escritos en la imagen (el WhatsApp se abre solo con cuenta, por /contactar/).
Si después del recorte queda muy poco aviso, la foto no se publica.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageFilter, ImageOps

# Devuelve, por imagen, cada línea con su caja y las cajas de sus palabras (en píxeles de la imagen original).
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $motor) { exit 1 }
$salida = @{}
foreach ($ruta in (Get-Content -LiteralPath $env:CT_OCR_LISTA -Encoding UTF8)) {
  if (-not $ruta) { continue }
  try {
    $archivo = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ruta)) ([Windows.Storage.StorageFile])
    $flujo = Esperar ($archivo.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $deco = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($flujo)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $escala = [Math]::Max(1, [Math]::Min(4, [Math]::Floor(1600 / [Math]::Max(1, $deco.PixelWidth))))
    $tr = New-Object Windows.Graphics.Imaging.BitmapTransform
    $tr.ScaledWidth = $deco.PixelWidth * $escala
    $tr.ScaledHeight = $deco.PixelHeight * $escala
    $tr.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
    $bmp = Esperar ($deco.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $tr, [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $lineas = @()
    foreach ($l in $res.Lines) {
      $pal = @()
      foreach ($w in $l.Words) { $r = $w.BoundingRect; $pal += ,@($w.Text, [int]($r.X / $escala), [int]($r.Y / $escala), [int]($r.Width / $escala), [int]($r.Height / $escala)) }
      $lineas += ,@{ t = $l.Text; w = $pal }
    }
    $salida[$ruta] = $lineas
    $flujo.Dispose()
  } catch { }  # sin leer no es sin texto: queda fuera de la salida
}
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$salida | ConvertTo-Json -Compress -Depth 6
"""

# Cabecera del post: hora relativa o «Seguir» junto al nombre del autor.
CABECERA = re.compile(r"(\b\d{1,2}\s?(min|h|d|sem|s)\b\s*[·.•]?)|(\b\d{1,2} de (ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic))|"
                      r"(\ba las? \d{1,2}:\d{2})|(\bseguir\b)|(\bfollow\b)|(\bahora\b\s*[·.•])|(·\s*$)", re.I)
# Desde aquí hacia abajo es interfaz de Facebook o comentarios de terceros.
PIE = re.compile(r"(escribe un comentario|comentario p[uú]blico|\bresponder\b|\bcompartir\b|\bme gusta\b|m[aá]s relevantes|"
                 r"ver m[aá]s comentarios|escribe una respuesta|m[aá]s recientes|ver \d+ respuestas?|\brespuestas?\b|\bcomentar\b|\bcomentarios?\b|\bcompartido|write a comment|\breply\b|\blike\b|\bshare\b)", re.I)
CELULAR = re.compile(r"\d")


def ocr_cajas(rutas: list[str], timeout: int = 900) -> dict[str, list]:
    """{ruta: [{t: texto de la línea, w: [[palabra, x, y, ancho, alto], …]}, …]}; {} si el OCR no está disponible."""
    rutas = [str(Path(r).resolve()) for r in rutas if r and Path(r).is_file()]
    if not rutas or os.name != "nt":
        return {}
    with tempfile.TemporaryDirectory() as d:
        # copia con más contraste solo para leer: muchas capturas salen grises (con un velo encima) y el OCR no ve
        # el texto chico; las coordenadas no cambian porque la copia tiene el mismo tamaño
        copias = {}
        for i, r in enumerate(rutas):
            try:
                with Image.open(r) as im:
                    c = ImageOps.autocontrast(ImageOps.exif_transpose(im).convert("L"), cutoff=2)
                destino = Path(d) / f"{i}.png"
                c.save(destino)
                copias[str(destino)] = r
            except OSError:
                continue
        lista = Path(d) / "lista.txt"
        lista.write_text("\n".join(copias), encoding="utf-8-sig")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                               env={**os.environ, "CT_OCR_LISTA": str(lista)}, capture_output=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired):
            return {}
    try:
        datos = json.loads(r.stdout.decode("utf-8", "ignore") or "{}")
    except ValueError:
        return {}
    salida = {}
    for copia, lineas in datos.items():
        ruta = copias.get(str(Path(copia)), copias.get(copia))
        if not ruta:
            continue
        if isinstance(lineas, dict):  # ConvertTo-Json aplana listas de un elemento
            lineas = [lineas]
        normal = []
        for l in lineas or []:
            palabras = l.get("w") or []
            if palabras and not isinstance(palabras[0], list):
                palabras = [palabras]
            normal.append({"t": l.get("t") or "", "w": [p for p in palabras if isinstance(p, list) and len(p) == 5]})
        salida[ruta] = normal
    return salida


def _caja_linea(l):
    xs = [p[1] for p in l["w"]] or [0]
    ys = [p[2] for p in l["w"]] or [0]
    return min(xs), min(ys), max(p[1] + p[3] for p in l["w"]) if l["w"] else 0, max(p[2] + p[4] for p in l["w"]) if l["w"] else 0


def _es_nombre(l, ancho):
    """Texto chico junto a la foto de perfil (en una captura de 420 px: x ≈ 45-80, letra ≤ 17 px)."""
    return ancho * 0.095 <= _caja_linea(l)[0] <= ancho * 0.21 and _alto_letra(l) <= max(17, ancho * 0.042)


def _alto_letra(l):
    return max((p[4] for p in l["w"]), default=99)


def _numeros(lineas):
    """Cajas de números de celular escritos en la imagen, aunque el OCR los parta en varias palabras o los pegue a
    letras («■973080447.col», «Wsp:987 654 321»). Se difumina toda serie de 7 o más dígitos (también la que quedó
    cortada en el borde de la foto). Precios como «S/ 1500» (4 dígitos) no se tocan."""
    cajas = []
    for l in lineas:
        pal = l["w"]
        i = 0
        while i < len(pal):
            if len(re.sub(r"\D", "", pal[i][0])) < 2:
                i += 1
                continue
            j, digitos = i, ""
            while j < len(pal) and len(re.sub(r"\D", "", pal[j][0])) >= 2:
                digitos += re.sub(r"\D", "", pal[j][0])
                j += 1
            if len(digitos) >= 7:
                cajas.append((min(p[1] for p in pal[i:j]), min(p[2] for p in pal[i:j]),
                              max(p[1] + p[3] for p in pal[i:j]), max(p[2] + p[4] for p in pal[i:j])))
            i = j
    return cajas


def _velada(im):
    """Fondo con el velo claro que Facebook pone detrás de una ventana: casi nada oscuro (medido en 12 capturas reales
    del 21-12-2026: con velo, el 5 % más oscuro queda en 185 o más; en fotos normales, 103 o menos)."""
    tonos = im.convert("L").histogram()
    return sum(tonos[:170]) < im.width * im.height * 0.05


def _zona_del_aviso(lineas, ancho, alto):
    """(arriba, abajo, derecha): la parte de la captura que es del aviso, sin autor ni comentarios. derecha = None si no
    hay columna de comentarios a la derecha."""
    arriba, abajo = 0, alto
    es_post = any(PIE.search(l["t"]) for l in lineas) or any(
        CABECERA.search(l["t"]) or (_es_nombre(l, ancho) and _caja_linea(l)[1] < ancho * 0.1)
        for l in lineas if _caja_linea(l)[1] < alto * 0.3)
    # captura de un chat de WhatsApp: arriba el nombre de quien escribió («~ Kevin Paz  +51 941…»)
    for l in lineas:
        x0, y0, x1, y1 = _caja_linea(l)
        if y0 < alto * 0.1 and (l["t"].lstrip().startswith("~") or "+51" in l["t"].replace(" ", "")):
            arriba = max(arriba, y1 + 6)
    if es_post:
        # 1) cabecera. En la captura de un post el nombre va arriba, a la derecha de la foto de perfil (x ≈ 45-80 px)
        #    y en letra chica; la hora gris («30 min ·») a veces el OCR no la lee, por eso se usa la posición.
        cabecera = [l for l in lineas if _caja_linea(l)[1] < alto * 0.4 and _caja_linea(l)[0] < ancho * 0.5 and (
            CABECERA.search(l["t"]) or (_es_nombre(l, ancho)))]
        if cabecera:
            arriba = max(_caja_linea(l)[3] for l in cabecera) + 8
            if min(_caja_linea(l)[1] for l in cabecera) < ancho * 0.07:
                arriba = max(arriba, int(ancho * 0.135))  # foto de perfil (≈40 px) y la línea de la hora
        # 2) pie: la primera línea de interfaz/comentarios por debajo del inicio del aviso
        for l in sorted(lineas, key=lambda l: _caja_linea(l)[1]):
            x0, y0, x1, y1 = _caja_linea(l)
            if x0 > ancho * 0.5:
                continue  # columna de comentarios a la derecha: se quita por ancho, no por alto
            # también la cabecera de un comentario («Heidi Madera · 1 min»): nombre de un tercero
            if y0 > arriba + 10 and (PIE.search(l["t"]) or CABECERA.search(l["t"])):
                # la barra de reacciones (íconos sin texto) suele ir ~40 px encima de «Me gusta / Responder»
                abajo = max(arriba + 1, y0 - 6)
                break
        # post de solo texto sin pie reconocido: se deja hasta la barra de reacciones (lo de más abajo suele
        # ser el borde del siguiente comentario)
        cuerpo = [l for l in lineas if _caja_linea(l)[1] >= arriba]
        if abajo == alto and cuerpo and all(_alto_letra(l) <= 22 for l in cuerpo):
            abajo = min(alto, max(_caja_linea(l)[3] for l in cuerpo) + 40)
    # columna de comentarios a la derecha (captura hecha en computadora): se corta el ancho antes de ella
    derecha = None
    der = [l for l in lineas if PIE.search(l["t"]) and _caja_linea(l)[0] > ancho * 0.5]
    if der:
        x_col = min(_caja_linea(l)[0] for l in lineas if _caja_linea(l)[0] > ancho * 0.45)
        derecha = max(int(ancho * 0.4), x_col - 44)  # incluye la foto de perfil de quien comenta
    return arriba, abajo, derecha


def texto_del_aviso(ruta, lineas) -> list[str]:
    """Las líneas que quedan dentro del aviso, de arriba hacia abajo (sin el autor ni comentarios de terceros)."""
    with Image.open(ruta) as im:
        ancho, alto = ImageOps.exif_transpose(im).size
    lineas = [l for l in (lineas or []) if l["w"]]
    arriba, abajo, derecha = _zona_del_aviso(lineas, ancho, alto)
    dentro = []
    for l in lineas:
        x0, y0, x1, y1 = _caja_linea(l)
        if y0 >= arriba - 4 and y1 <= abajo + 4 and x0 < (derecha or ancho):
            dentro.append((y0, x0, l["t"]))
    return [t for _, _, t in sorted(dentro)]


def _ruta_rechazadas():
    base = Path(settings.MEDIA_ROOT).parent if len(sys.argv) > 1 and sys.argv[1] == "test" else Path(settings.BASE_DIR) / "datos"
    return base / "fotos_rechazadas.txt"


def rechazada(ruta) -> bool:
    """¿El equipo o la segunda revisión dijo que esta foto no se publica? Va por contenido (md5), en cualquier importador."""
    try:
        lista = _ruta_rechazadas().read_text(encoding="utf-8").split()
    except FileNotFoundError:
        return False
    return hashlib.md5(Path(ruta).read_bytes()).hexdigest() in lista


def rechazar(ruta):
    """No publicar esta foto nunca; el aviso sigue visible (fotos_con_celular.txt, en cambio, oculta el aviso)."""
    if not rechazada(ruta):
        with _ruta_rechazadas().open("a", encoding="utf-8") as f:
            f.write(hashlib.md5(Path(ruta).read_bytes()).hexdigest() + "\n")


def limpiar(ruta, lineas) -> Image.Image | None:
    """La foto lista para publicar (recortada y con números difuminados) o None si no queda aviso que mostrar."""
    if rechazada(ruta):
        return None
    with Image.open(ruta) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    ancho, alto = im.size
    lineas = [l for l in (lineas or []) if l["w"]]
    arriba, abajo, derecha = _zona_del_aviso(lineas, ancho, alto)
    if derecha and _velada(im.crop((0, 0, derecha, alto))):
        return None  # el post quedó gris y tapado por la ventana de comentarios: no hay foto que mostrar
    # 3) números de celular difuminados (antes de recortar, con las coordenadas originales)
    for x0, y0, x1, y1 in _numeros(lineas):
        caja = (max(0, x0 - 4), max(0, y0 - 4), min(ancho, x1 + 4), min(alto, y1 + 4))
        if caja[2] > caja[0] and caja[3] > caja[1]:
            im.paste(im.crop(caja).filter(ImageFilter.GaussianBlur(radius=max(6, (caja[3] - caja[1]) // 2))), caja[:2])
    if derecha:
        im = im.crop((0, 0, derecha, alto))
    if arriba or abajo < alto:
        if abajo - arriba < max(60, alto * 0.18):  # casi todo era nombre y comentarios: no vale la pena mostrarla
            return None
        im = im.crop((0, arriba, im.size[0], abajo))
    return recortar_captura(im)


# correo o currículum a la vista: es el dato personal de alguien, no la foto de un aviso (Ley 29733)
PERSONAL = re.compile(r"\S@\S+\.\w|\b(gmail|hotmail|outlook)\b|(resumen|perfil) profesional|formaci[oó]n acad[eé]mica"
                      r"|curr[ií]cul|hoja de vida|estado civil|fecha de nacimiento|^\W*experiencia laboral\W*$", re.I)


def con_datos_personales(fotos: dict, timeout: int = 900) -> tuple[set, set]:
    """Claude 24-12-2026: segunda revisión de las fotos YA limpias ({nombre: Image}). El OCR en gris no ve un número de
    color sobre fondo de color (4 de 148 salían con el celular legible); por canal y en alto contraste sí. Devuelve
    (las que muestran datos, las que el OCR no pudo leer completas): ninguna de las dos se publica."""
    if not fotos:
        return set(), set()
    with tempfile.TemporaryDirectory() as d:
        copias = {}
        for i, (nombre, im) in enumerate(fotos.items()):
            im = im.convert("RGB")
            im.thumbnail((640, 640))  # el tamaño en que se publica
            r, g, b = im.split()
            for j, v in enumerate((im, r, g, b, im.convert("L").point(lambda x: 255 if x > 200 else 0))):
                ruta = Path(d).resolve() / f"{i}_{j}.png"
                v.save(ruta)
                copias[str(ruta)] = nombre
        leidas = ocr_cajas(list(copias), timeout=timeout)
    delatan = {copias[r] for r, lineas in leidas.items()
               if _numeros(lineas) or any(PERSONAL.search(l["t"]) for l in lineas)}
    return delatan, {n for r, n in copias.items() if r not in leidas} - delatan


def _franjas_negras(im):
    """Filas casi negras y lisas (las bandas de una foto vista en la galería del celular)."""
    from PIL import ImageStat
    g = im.convert("L")
    ancho, alto = g.size
    paso = max(1, alto // 400)
    filas = []
    for y in range(0, alto, paso):
        st = ImageStat.Stat(g.crop((0, y, ancho, y + 1)))
        filas.append((y, st.mean[0] < 28 and st.stddev[0] < 10))
    return filas, paso


def recortar_captura(im):
    """Claude 01-12-2026 (Percy «corrige todo»): captura de una foto abierta en la galería del celular (hora, flecha,
    franjas negras, la foto y los botones abajo). Si hay una franja negra arriba y otra abajo, deja solo la foto del
    medio. Es conservador: sin las dos franjas (o si lo del medio es muy poco) devuelve la imagen tal cual."""
    ancho, alto = im.size
    if alto < 200:
        return im
    filas, paso = _franjas_negras(im)
    minimo = max(3, int(alto * 0.04 / paso))  # una franja de verdad mide al menos el 4 % del alto

    def primera_franja(orden):
        racha, ini = 0, None
        for y, negra in orden:
            if negra:
                racha += 1
                ini = y if ini is None else ini
            else:
                if racha >= minimo:
                    return ini, y
                racha, ini = 0, None
        return None

    arriba = primera_franja([f for f in filas if f[0] < alto * 0.45])
    abajo = primera_franja([f for f in reversed(filas) if f[0] > alto * 0.55])
    if not arriba or not abajo:
        return im
    y0, y1 = arriba[1], abajo[1] + paso  # fin de la franja de arriba / inicio de la de abajo
    if y1 - y0 < alto * 0.2:
        return im
    return im.crop((0, y0, ancho, y1))
