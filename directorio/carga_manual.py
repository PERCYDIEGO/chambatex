"""Percy 24-11-2026: cargar a mano, desde el admin, un lead que el buscador no trajo (un anuncio visto en un grupo, uno
que te pasaron por WhatsApp…). Queda igual que los importados: ficha «sin reclamar», sin nombre de la persona, con el
texto limpio (celulares, correos, enlaces y nombres tapados) y el WhatsApp guardado solo para el botón /contactar/.

Si el celular ya tiene ficha importada del mismo tipo, la publicación se suma a esa ficha (como hace el buscador);
si la ficha ya tiene dueño, no se toca.
"""
import hashlib
import re
from datetime import timedelta
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps

from avisos.models import Aviso
from cuentas.models import hash_celular, normalizar_celular

from .management.commands.importar_hipertex import (ENLACE_MARKETPLACE, ENLACE_OK, MAQUINA_A_ESPECIALIDAD, buscador, plano,
                                                     ref_privada, texto_anuncio)
from .models import Especialidad, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, TipoMaquina

PERSONAL = "personal"  # «taller busca personal»: va a Avisos, no a una ficha
TIPOS = [("taller", "Taller que da servicio (confecciona)"), ("proveedor", "Servicio (bordado, estampado, corte, ojal…)"),
         ("maquinista", "Maquinista que busca chamba"), ("tienda", "Venta de máquinas, telas o insumos"),
         (PERSONAL, "Taller que busca personal (sale en Avisos)")]
DIAS_AVISO = 14


class CargaError(Exception):
    pass


def _en_texto(modelo, texto):
    """Opciones del catálogo que el texto nombra como palabra entera («remalladora», «polos»…)."""
    t = f" {re.sub(r'[^a-z0-9ñ]+', ' ', plano(texto))} "
    return {o for clave, o in buscador(modelo).items() if len(clave) >= 4 and f" {clave} " in t}


def guardar_foto(archivo):
    """La foto subida, a webp de 640 px (sin datos EXIF: ahí puede ir la ubicación). Devuelve la ruta en media."""
    try:
        im = Image.open(archivo)
        im.draft("RGB", (1280, 1280))  # el JPEG se lee ya achicado: más rápido y con menos memoria (Vercel)
        im = ImageOps.exif_transpose(im).convert("RGB")
    except (OSError, ValueError) as e:
        raise CargaError("No pudimos abrir la foto: sube una imagen JPG, PNG o WEBP.") from e
    im.thumbnail((640, 640))
    buf = BytesIO()
    im.save(buf, "WEBP", quality=72, method=4)
    nombre = f"anuncios/m{hashlib.sha1(buf.getvalue()).hexdigest()[:15]}.webp"
    if default_storage.exists(nombre):
        return nombre
    return default_storage.save(nombre, ContentFile(buf.getvalue()))


@transaction.atomic
def cargar(*, tipo, texto, zona, whatsapp="", enlace="", foto=None, rubros=()):
    """Crea (o suma a su ficha) la publicación. Devuelve (perfil, aviso o None, nuevo: bool)."""
    cel = normalizar_celular(whatsapp)
    if whatsapp and not (len(cel) == 9 and cel.startswith("9")):
        raise CargaError("El WhatsApp debe tener 9 dígitos y empezar con 9.")
    ficha_tipo = "taller" if tipo == PERSONAL else tipo
    persona = ficha_tipo == "maquinista"
    limpio = texto_anuncio(texto, persona=persona)
    if not limpio and not foto:
        raise CargaError("Pega el texto del anuncio o sube su foto.")
    url = enlace.split("?")[0].strip() if enlace else ""
    valido = ENLACE_OK.match(url) or tipo != PERSONAL and ENLACE_MARKETPLACE.match(url)
    url = url if valido and not persona else ""  # maquinista = persona: su post muestra su nombre
    perfil = None
    if cel:
        perfil = Perfil.objects.filter(tipo=ficha_tipo, celular_huella=hash_celular(cel)).first()
        if perfil and perfil.reclamado:
            raise CargaError("Ese celular ya tiene una ficha con dueño: no la cambiamos. Si es otro negocio, deja el WhatsApp vacío.")
    img = guardar_foto(foto) if foto else ""
    ahora = timezone.localtime()
    entrada = {"url": url, "red": "tiktok" if "tiktok.com" in url else "facebook" if url else "", "img": img,
               "fecha": ahora.strftime("%Y-%m-%d %H:%M"), "texto": limpio}
    if perfil is None:  # sin WhatsApp: el mismo anuncio enviado dos veces (doble toque) cae en la misma ficha
        clave = cel or hashlib.sha1((url or img or limpio).encode()).hexdigest()
        perfil = Perfil.objects.filter(origen_ref=ref_privada(f"manual:{ficha_tipo}:{clave}"), dueno=None).first()
    # clave de deduplicar: el texto es la identidad (misma que usa importar_avisos_leads,
    # con prefijo hxl: y prefijo "0|") para que un lead del buzón y uno manual no dupliquen.
    huella = "hxl:" + hashlib.sha1(f"0|{(limpio or url or img)[:120]}".encode()).hexdigest()[:40]
    if tipo == PERSONAL and Aviso.objects.filter(origen_ref=huella).exists():
        raise CargaError("Ese aviso ya está cargado.")
    if perfil and tipo != PERSONAL and any((e.get("texto") or "") == limpio and (e.get("img") or "") == img and e.get("url", "") == url
                                           for e in perfil.enlaces or []):
        raise CargaError("Esa publicación ya está en su ficha.")
    nuevo = perfil is None
    if nuevo:
        perfil = Perfil(origen=Perfil.Origen.IMPORTADO, origen_ref=ref_privada(f"manual:{ficha_tipo}:{clave}"),
                        tipo=ficha_tipo, nombre="Ficha cargada a mano", celular_huella=hash_celular(cel) if cel else "",
                        anuncios=0, da_servicio=tipo != PERSONAL)
    perfil.zona = zona or perfil.zona
    perfil.whatsapp_anuncio = cel or perfil.whatsapp_anuncio
    if tipo != PERSONAL:  # el aviso de personal va a Avisos, no a «Sus anuncios» de la ficha
        perfil.enlaces = [entrada] + [e for e in (perfil.enlaces or []) if e.get("url") != url or not url][:3]
    perfil.anuncios = min((perfil.anuncios or 0) + 1, 32000)
    perfil.ultimo_anuncio = ahora.date()
    if entrada["red"] and entrada["red"] not in (perfil.redes or ""):
        perfil.redes = ",".join(filter(None, [perfil.redes, entrada["red"]]))[:40]
    perfil.save()
    # lo que el texto nombra: prendas, servicios, máquinas (y rubros si es tienda); se suma a lo que ya tenía
    perfil.prendas.add(*_en_texto(Prenda, texto))
    if ficha_tipo == "proveedor":
        perfil.servicios.add(*_en_texto(Servicio, texto))
    if ficha_tipo == "tienda":
        perfil.rubros.add(*(set(rubros) | _en_texto(Rubro, texto)))
    maqs = _en_texto(TipoMaquina, texto)
    for m in maqs:
        MaquinaPerfil.objects.get_or_create(perfil=perfil, tipo=m)
    esp = Especialidad.objects.filter(activo=True, slug__in={MAQUINA_A_ESPECIALIDAD.get(m.slug) for m in maqs} - {None})
    if persona:
        if not perfil.especialidad_id:
            perfil.especialidad = esp.first()
        perfil.otros_oficios.set([e for e in esp if e != perfil.especialidad])
    if tipo == PERSONAL:
        perfil.busca_personal.add(*esp)
    perfil.activo, perfil.oculto_por = True, ""  # la cargó el equipo a propósito: se muestra
    perfil.nombre = perfil.titulo_publico
    if nuevo:
        perfil.slug = ""
    perfil.save()
    aviso = None
    if tipo == PERSONAL:
        from avisos.management.commands.importar_avisos_personal import limpiar_extra, titulo_aviso
        detalle = limpiar_extra(limpio) if limpio else "Mira la foto del anuncio."
        aviso = Aviso.objects.create(
            autor=None, perfil=perfil, tipo=Aviso.Tipo.PERSONAL, origen=Aviso.Origen.IMPORTADO,
            origen_ref=huella,
            titulo=titulo_aviso(perfil, detalle), detalle=detalle[:1200], zona=perfil.zona, enlace=url, foto=img,
            creado=timezone.now(), vence=timezone.now() + timedelta(days=DIAS_AVISO), estado=Aviso.Estado.ACTIVO)
    return perfil, aviso, nuevo
