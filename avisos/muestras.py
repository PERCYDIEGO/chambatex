"""Fotos y video de la muestra en el aviso del cliente «Busco taller para mi confección».

Percy 03-12-2026: «para los nuevos avisos de clientes se deberá adjuntar la muestra y/o video para que los talleres
lo tengan en cuenta y puedan cotizarlo».

- Fotos: hasta MAX_FOTOS. El navegador las achica antes de subir (Vercel no acepta envíos de más de 4.5 MB) y el
  servidor les quita el EXIF (ubicación del celular) con sitio.imagenes.limpiar.
- Video: uno, hasta MAX_VIDEO_MB. En la nube no pasa por Django: el navegador lo sube directo a Supabase Storage con un
  permiso firmado (firmar_video) y el formulario solo manda la ruta. En local va en el mismo formulario.
- Es obligatorio al menos una foto o el video (clean_muestra).
"""
import re
import uuid

from django import forms
from django.conf import settings
from django.core.files.storage import storages

MAX_FOTOS = 4
MAX_VIDEO_MB = 50
TIPOS_VIDEO = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm", "video/3gpp": "3gp"}


def almacen_videos():
    return storages["videos"] if "videos" in settings.STORAGES else storages["default"]


def subida_directa() -> bool:
    """En la nube el video se sube directo a Supabase (Vercel corta los envíos grandes)."""
    return bool(settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY)


class VariasFotos(forms.ClearableFileInput):
    allow_multiple_selected = True


class CampoFotos(forms.FileField):
    widget = VariasFotos

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        archivos = [a for a in (data if isinstance(data, (list, tuple)) else [data]) if a]
        if len(archivos) > MAX_FOTOS:
            raise forms.ValidationError(f"Sube hasta {MAX_FOTOS} fotos.")
        from sitio.imagenes import limpiar
        limpias = []
        for a in archivos:
            try:
                limpias.append(limpiar(a))  # valida que sea imagen, la achica y le quita EXIF
            except Exception:
                raise forms.ValidationError("Una de las fotos no se pudo abrir. Prueba con otra (JPG o PNG).")
        return limpias


def agregar_campos(form):
    """Agrega fotos + video al formulario del aviso. Solo se ven y se exigen en «Busco taller»."""
    form.fields["fotos"] = CampoFotos(
        label="Muestra de tu prenda: fotos",
        help_text=f"Obligatorio: al menos 1 foto o 1 video. De la prenda, de una parecida o un dibujo (hasta {MAX_FOTOS}). "
                  "Sin muestra el taller no puede cotizarte.",
        widget=VariasFotos(attrs={"accept": "image/*", "data-comprimir": "1600"}))
    form.fields["video"] = forms.FileField(
        label="Muestra de tu prenda: video", required=False,
        help_text=f"O en vez de fotos, un video corto de la prenda (hasta {MAX_VIDEO_MB} MB).",
        widget=forms.ClearableFileInput(attrs={"accept": "video/*", "data-video-directo": "1" if subida_directa() else "",
                                               "data-max-mb": str(MAX_VIDEO_MB)}))
    form.fields["video_ruta"] = forms.CharField(required=False, widget=forms.HiddenInput(attrs={"data-video-ruta": "1"}))
    for nombre in ("fotos", "video"):
        form.fields[nombre].mostrar_si = "tipo=taller"
        form.fields[nombre].obligatorio_si_se_ve = True
    form.campos_muestra = ("fotos", "video", "video_ruta")
    # council UX: la muestra va justo después de «Cuéntanos un poco más», no al final
    orden = list(form.fields)
    if "detalle" in orden:
        for n in form.campos_muestra:
            orden.remove(n)
        i = orden.index("detalle") + 1
        orden[i:i] = list(form.campos_muestra)
        form.order_fields(orden)
    # ejemplos para el cliente cuando elige «Busco taller» (el JS los cambia según el tipo)
    if "titulo" in form.fields:
        form.fields["titulo"].widget.attrs["data-ph-taller"] = "Ej.: Busco taller para 300 polos piqué"
    if "detalle" in form.fields:
        form.fields["detalle"].widget.attrs["data-ph-taller"] = "Ej.: Algodón, tallas S a XL, 300 unidades, para dentro de 3 semanas."


def clean_muestra(form, datos, usuario):
    """Exige foto o video en «Busco taller» y valida el video subido directo. Devuelve los datos sin estos campos."""
    from .models import Aviso, AvisoAdjunto
    fotos = datos.pop("fotos", None) or []
    video = datos.pop("video", None)
    ruta = (datos.pop("video_ruta", "") or "").strip()
    form.muestra = {"fotos": [], "video": None, "video_ruta": ""}
    if datos.get("tipo") != Aviso.Tipo.TALLER:
        return
    if video:
        tipo = getattr(video, "content_type", "") or ""
        if tipo not in TIPOS_VIDEO:
            form.add_error("video", "Sube el video en MP4 o MOV.")
            video = None
        elif video.size > MAX_VIDEO_MB * 1024 * 1024:
            form.add_error("video", f"El video pesa más de {MAX_VIDEO_MB} MB. Grábalo más corto.")
            video = None
    if ruta:
        if not (usuario and re.fullmatch(rf"muestras/u{usuario.pk}/[0-9a-f]{{32}}\.(mp4|mov|webm|3gp)", ruta)):
            form.add_error("video", "No pudimos recibir el video. Vuelve a elegirlo.")
            ruta = ""
        elif AvisoAdjunto.objects.filter(archivo=ruta).exists():
            form.add_error("video", "Ese video ya está en otro aviso. Vuelve a elegirlo.")
            ruta = ""
        else:
            alm = almacen_videos()
            try:
                tam, tipo = alm.info(ruta) if hasattr(alm, "info") else (alm.size(ruta), "video/mp4")
            except Exception:
                tam, tipo = 0, ""
            if not tam:
                form.add_error("video", "El video no terminó de subir. Vuelve a elegirlo.")
                ruta = ""
            elif tam > MAX_VIDEO_MB * 1024 * 1024 or not tipo.startswith("video/"):
                alm.delete(ruta)
                form.add_error("video", f"Sube un video MP4 o MOV de hasta {MAX_VIDEO_MB} MB.")
                ruta = ""
    if not (fotos or video or ruta) and not form.errors.get("video"):
        form.add_error("fotos", "Sube al menos una foto de la muestra (o un video). Sin muestra el taller no puede cotizarte.")
    form.muestra = {"fotos": fotos, "video": video, "video_ruta": ruta}


def guardar(aviso, form):
    """Crea los adjuntos del aviso recién publicado."""
    from .models import AvisoAdjunto
    m = getattr(form, "muestra", None) or {}
    for i, foto in enumerate(m.get("fotos") or []):
        AvisoAdjunto.objects.create(aviso=aviso, tipo=AvisoAdjunto.Tipo.FOTO, orden=i, archivo=foto)
    if m.get("video_ruta"):
        AvisoAdjunto.objects.create(aviso=aviso, tipo=AvisoAdjunto.Tipo.VIDEO, orden=9, archivo=m["video_ruta"])
    elif m.get("video"):
        v = m["video"]
        v.name = f"{uuid.uuid4().hex}.{TIPOS_VIDEO.get(v.content_type, 'mp4')}"
        AvisoAdjunto.objects.create(aviso=aviso, tipo=AvisoAdjunto.Tipo.VIDEO, orden=9, archivo=v)


def firmar_video(usuario, tipo: str, tamano: int) -> dict:
    """Permiso de un solo uso para que el navegador suba el video directo a Supabase."""
    import json

    if tipo not in TIPOS_VIDEO:
        return {"error": "Sube el video en MP4 o MOV."}
    if tamano > MAX_VIDEO_MB * 1024 * 1024:
        return {"error": f"El video pesa más de {MAX_VIDEO_MB} MB. Grábalo más corto."}
    if not subida_directa():
        return {"directo": False}
    ruta = f"muestras/u{usuario.pk}/{uuid.uuid4().hex}.{TIPOS_VIDEO[tipo]}"
    alm = almacen_videos()
    with alm._pedir("POST", f"/object/upload/sign/{alm.bucket}/{ruta}", b"{}", "application/json") as r:
        datos = json.load(r)
    return {"directo": True, "ruta": ruta, "subir": alm._base + datos["url"]}
