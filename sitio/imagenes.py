"""Fotos subidas: se achican, se pasan a JPEG/WEBP y se les quitan los metadatos
(EXIF con la ubicación del celular, marcas de IA, etc.)."""
import uuid
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_LADO = 1600
MAX_PIXELES = 40_000_000


def limpiar(archivo, max_lado: int = MAX_LADO) -> ContentFile:
    try:
        img = Image.open(archivo)
        if img.width * img.height > MAX_PIXELES:
            raise ValidationError("La imagen es demasiado grande.")
        img = ImageOps.exif_transpose(img)
    except ValidationError:
        raise
    except Exception as exc:  # archivo que no es imagen
        raise ValidationError("Sube una foto en JPG, PNG o WEBP.") from exc
    img = img.convert("RGB")
    img.thumbnail((max_lado, max_lado))
    salida = BytesIO()
    img.save(salida, "WEBP", quality=82, method=4)  # sin exif: Pillow no lo copia si no se pasa
    return ContentFile(salida.getvalue(), name=f"{uuid.uuid4().hex}.webp")  # nombre imposible de adivinar


def cuadrar(archivo, lado: int = 480) -> ContentFile:
    """Foto de perfil: recorte cuadrado al centro, sin metadatos, en WEBP."""
    try:
        img = Image.open(archivo)
        if img.width * img.height > MAX_PIXELES:
            raise ValidationError("La imagen es demasiado grande.")
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):  # logos PNG transparentes: fondo blanco, no negro
            img = img.convert("RGBA")
            fondo = Image.new("RGB", img.size, (255, 255, 255))
            fondo.paste(img, mask=img.getchannel("A"))
            img = fondo
        img = img.convert("RGB")
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError("Sube una foto en JPG, PNG o WEBP.") from exc
    img = ImageOps.fit(img, (lado, lado), method=Image.LANCZOS, centering=(0.5, 0.4))
    salida = BytesIO()
    img.save(salida, "WEBP", quality=85, method=4)
    return ContentFile(salida.getvalue(), name=f"{uuid.uuid4().hex}.webp")


def almacen_privado():
    """Capturas de pago y pruebas de reclamo: fuera de la carpeta pública."""
    from django.core.files.storage import storages
    return storages["privado"]
