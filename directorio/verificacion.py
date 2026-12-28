"""Verificación de talleres, maquinistas y proveedores (Percy 03-12-2026).

No se pide al registrarse: se pide **antes de cerrar un trato** en el chat (chat.servicios.responder → «Acepto»).
Los documentos van al almacén privado y solo los ve el equipo; en la ficha solo sale el sello «Verificado».
"""
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import DIAS_SELLO, TIPOS_VERIFICABLES, DocumentoVerificacion, Perfil, Tipo, Verificacion

D = DocumentoVerificacion.Tipo

MAX_POR_TIPO = 6
MAX_PDF_MB = 3
TIPOS_DOCUMENTO = {D.RECIBO, D.PROPIEDAD, D.ALQUILER, D.RUC, D.LICENCIA, D.CERTIFICADO}  # aceptan PDF
FOTOS_QUE_QUEDAN = {D.MAQUINAS}  # al borrar documentos tras revisar, solo quedan las fotos de máquinas
ROLES_VERIFICABLES = {"taller", "maquinista", "proveedor"}

# Lo que se pide a cada tipo de ficha: (clave, título, tipos de documento que la cumplen, mínimo, ayuda)
_LOCAL = [
    ("recibo", "Recibo de luz o agua del local", (D.RECIBO,), 1,
     "De los últimos 3 meses. Que se vea la dirección. Puede estar a nombre del dueño del local."),
    ("local", "Eres dueño o alquilas el local", (D.PROPIEDAD, D.ALQUILER), 1,
     "Título, constancia de propietario, contrato o recibo de alquiler."),
    ("maquinas", "Fotos de tus máquinas", (D.MAQUINAS,), 4,
     "Mínimo 4. Pon en una foto un papel que diga «ChambaTex» y la fecha de hoy."),
    ("personal", "Fotos del personal trabajando", (D.PERSONAL,), 1,
     "Gente cosiendo o trabajando en el local. Sirve para ver que el taller está en producción."),
]
REQUISITOS = {
    Tipo.TALLER: _LOCAL,
    Tipo.PROVEEDOR: [(c, t.replace("tus máquinas", "tus máquinas o equipos"), d, m, a) for c, t, d, m, a in _LOCAL],
    Tipo.MAQUINISTA: [
        ("dni", "Tu DNI", (D.DNI,), 1, "Foto del DNI por delante. Solo lo ve el equipo de ChambaTex."),
        ("recibo", "Recibo de luz o agua de tu casa", (D.RECIBO,), 1, "De los últimos 3 meses. Que se vea la dirección."),
        ("trabajo", "Foto tuya trabajando en máquina", (D.TRABAJO,), 1,
         "Que se te vea cosiendo. Pon un papel que diga «ChambaTex» y la fecha de hoy."),
    ],
}
OPCIONALES = {
    Tipo.TALLER: [(D.RUC, "Ficha RUC"), (D.LICENCIA, "Licencia municipal o de Defensa Civil")],
    Tipo.PROVEEDOR: [(D.RUC, "Ficha RUC"), (D.LICENCIA, "Licencia municipal o de Defensa Civil")],
    Tipo.MAQUINISTA: [(D.CERTIFICADO, "Certificados de cursos")],
}
# Percy 07-12-2026 («que todos puedan verificarse… cliente etc.»): DNI, y la ficha RUC si es marca. Van a la cuenta.
_DNI_CUENTA = ("dni", "Tu DNI", (D.DNI,), 1, "Foto del DNI por delante. Solo lo ve el equipo de ChambaTex; no sale en la web.")
REQUISITOS["cliente"] = [_DNI_CUENTA]
REQUISITOS["marca"] = [_DNI_CUENTA, ("ruc", "Ficha RUC de tu marca", (D.RUC,), 1,
                                     "La ficha RUC de SUNAT (foto o PDF). Que se vea la razón social y que esté activa.")]
ROLES_CUENTA = ("cliente", "marca")
NOMBRE_TIPO = {Tipo.TALLER: "su taller", Tipo.MAQUINISTA: "su perfil de maquinista", Tipo.PROVEEDOR: "su negocio"}


def q_vigente(prefijo=""):
    return Q(**{f"{prefijo}verificacion__estado": Verificacion.Estado.APROBADA,
                f"{prefijo}verificacion__vence__gt": timezone.now()})


def de(perfil) -> Verificacion:
    v, _ = Verificacion.objects.get_or_create(perfil=perfil)
    return v


def de_cuenta(usuario) -> Verificacion:
    """Verificación de un cliente o una marca (no tienen ficha): va a la cuenta."""
    v, _ = Verificacion.objects.get_or_create(usuario=usuario, perfil=None)
    return v


def de_usuario(usuario):
    """La verificación de cualquier cuenta: la de su ficha verificable o la de su cuenta (o None)."""
    if not getattr(usuario, "is_authenticated", False):
        return None
    perfil = ficha_verificable(usuario)
    if perfil is not None:
        return perfil.verificacion_o_none
    return Verificacion.objects.filter(usuario=usuario).first()


def usuario_verificado(usuario) -> bool:
    v = de_usuario(usuario)
    return bool(v and v.vigente)


def vigente(perfil) -> bool:
    v = getattr(perfil, "verificacion", None) if perfil else None
    try:
        return bool(v and v.vigente)
    except Verificacion.DoesNotExist:
        return False


def tiene_numeros(perfil) -> bool:
    return bool(perfil) and perfil.tipo in (Tipo.TALLER, Tipo.PROVEEDOR)


def tiene_video(perfil) -> bool:
    """El video del taller es parte del sello «Capacidad comprobada» (no se pide a maquinistas)."""
    return bool(perfil) and perfil.tipo in (Tipo.TALLER, Tipo.PROVEEDOR)


def checklist(v: Verificacion) -> list[dict]:
    """[{clave, titulo, ayuda, tipos, minimo, docs, listo}] para la página y para saber si está completa."""
    docs = list(v.documentos.all())
    salida = []
    for clave, titulo, tipos, minimo, ayuda in REQUISITOS.get(v.tipo, []):
        suyos = [d for d in docs if d.tipo in tipos]
        salida.append({"clave": clave, "titulo": titulo, "ayuda": ayuda, "tipos": tipos, "minimo": minimo,
                       "docs": suyos, "listo": len(suyos) >= minimo, "acepta_pdf": any(t in TIPOS_DOCUMENTO for t in tipos)})
    if tiene_video(v.perfil):
        salida.append({"clave": "video", "titulo": "Video corto del taller",
                       "ayuda": "De 30 a 60 segundos, grabado hoy: que se vean el taller y las máquinas. "
                                "Pega el enlace del video (YouTube, Facebook, TikTok o Drive).",
                       "tipos": (), "minimo": 0, "docs": [], "listo": bool(v.video_url), "acepta_pdf": False})
    if tiene_numeros(v.perfil):
        salida.append({"clave": "numeros", "titulo": "Cuántas máquinas y personas", "ayuda": "", "tipos": (),
                       "minimo": 0, "docs": [], "listo": bool(v.num_maquinas and v.num_personas), "acepta_pdf": False})
    return salida


def validar_video_url(url: str) -> str:
    """El video va como enlace para que no choque con el límite de subida del servidor."""
    from urllib.parse import urlparse
    url = (url or "").strip()
    if not url:
        return ""
    if len(url) > 300:
        raise ValueError("El enlace del video es demasiado largo.")
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise ValueError("Pega el enlace completo del video (empieza con https://).")
    return url


def faltan(v: Verificacion) -> list[str]:
    falta = [c["titulo"] for c in checklist(v) if not c["listo"]]
    if v.documentos.filter(tipo__in=[D.PERSONAL, D.TRABAJO]).exists() and not v.permiso_fotos:
        falta.append("Confirmar el permiso de las personas que salen en las fotos")
    return falta


def validar_archivo(archivo, tipo: str):
    """Devuelve el archivo listo para guardar (fotos sin EXIF en webp) o lanza ValueError con el mensaje."""
    nombre = (getattr(archivo, "name", "") or "").lower()
    contenido_tipo = (getattr(archivo, "content_type", "") or "").lower()
    if nombre.endswith(".pdf") or contenido_tipo == "application/pdf":
        if tipo not in TIPOS_DOCUMENTO:
            raise ValueError("Aquí van fotos (JPG o PNG), no PDF.")
        if archivo.size > MAX_PDF_MB * 1024 * 1024:
            raise ValueError(f"El PDF pesa más de {MAX_PDF_MB} MB. Mejor toma una foto del documento.")
        inicio = archivo.read(5)
        archivo.seek(0)
        if inicio != b"%PDF-":
            raise ValueError("Ese archivo no es un PDF válido.")
        return archivo
    from sitio.imagenes import limpiar
    try:
        return limpiar(archivo)  # valida que sea imagen, la achica y le quita la ubicación (EXIF)
    except Exception:
        raise ValueError("Una foto no se pudo abrir. Prueba con otra (JPG o PNG).")


def agregar(v: Verificacion, tipo: str, archivos) -> list[str]:
    """Guarda los archivos de un tipo. Devuelve los errores (uno por archivo malo)."""
    errores = []
    ya = v.documentos.filter(tipo=tipo).count()
    for archivo in list(archivos)[: max(0, MAX_POR_TIPO - ya)]:
        try:
            limpio = validar_archivo(archivo, tipo)
        except ValueError as e:
            errores.append(str(e))
            continue
        DocumentoVerificacion.objects.create(verificacion=v, tipo=tipo, archivo=limpio,
                                             nombre=(getattr(archivo, "name", "") or "")[:120])
    return errores


def enviar(v: Verificacion, request=None) -> list[str]:
    """Pasa a revisión si está completa. Devuelve lo que falta (vacío = enviada)."""
    falta = faltan(v)
    if falta:
        return falta
    v.estado, v.enviada, v.nota = Verificacion.Estado.REVISION, timezone.now(), ""
    v.save(update_fields=["estado", "enviada", "nota"])
    _avisar_equipo(v)
    return []


def _avisar_equipo(v: Verificacion):
    from sitio.notificaciones import avisar_telegram, enlace_admin
    texto = ("🛡️ Verificación por revisar en ChambaTex\n"
             f"{v.tipo_display}: {v.nombre} · {v.documentos.count()} archivo(s)\n"
             + (f"{v.num_maquinas} máquinas · {v.num_personas} personas\n" if v.num_maquinas else "")
             + (f"Video: {v.video_url}\n" if v.video_url else "")
             + ("Hay un trato esperando: revísala pronto.\n" if v.perfil_id else "")
             + _aviso_series(v)
             + f"Revisar y aprobar: {enlace_admin('directorio', 'verificacion', v.pk)}")
    transaction.on_commit(lambda: avisar_telegram(texto))


def _aviso_series(v: Verificacion) -> str:
    """Para el equipo: series de máquinas que ya figuran en otra ficha (Percy 07-12-2026: la serie la hace única)."""
    if not v.perfil_id:
        return ""
    repetidas = list(v.perfil.maquinas.filter(serie_repetida=True).select_related("tipo"))
    if not repetidas:
        return ""
    return "⚠️ Serie repetida en otra ficha: " + ", ".join(f"{m.tipo.nombre} ({m.serie})" for m in repetidas[:4]) + "\n"


def _capacidad_de(perfil, v: Verificacion):
    """Total y desglose por tipo (recta, remalladora…) para el sello de capacidad."""
    filas = list(perfil.maquinas.filter(cantidad__gt=0).select_related("tipo").order_by("-cantidad", "tipo__nombre"))
    total = sum(m.cantidad for m in filas) or (v.num_maquinas or 0)
    detalle = " · ".join(f"{m.cantidad} {m.tipo.nombre.lower()}" for m in filas[:4])
    return total, detalle[:200]


def _marcar_sellos(v: Verificacion):
    """Graba los sellos según lo que subió el taller; luego los documentos se borran y el sello queda."""
    cuenta = {t: v.documentos.filter(tipo=t).count() for t in DocumentoVerificacion.Tipo.values}
    if not v.perfil_id:  # cliente o marca
        v.tiene_identidad = cuenta[D.DNI] >= 1
        v.tiene_ruc = v.tipo == "marca" and cuenta[D.RUC] >= 1
        return
    v.tiene_direccion = cuenta[D.RECIBO] >= 1 and (cuenta[D.PROPIEDAD] + cuenta[D.ALQUILER]) >= 1
    if v.perfil.tipo == Tipo.MAQUINISTA:
        v.tiene_identidad = cuenta[D.DNI] >= 1 and cuenta[D.RECIBO] >= 1
        v.tiene_trabajo = cuenta[D.TRABAJO] >= 1
    else:
        v.capacidad_total, v.capacidad_detalle = _capacidad_de(v.perfil, v)
        v.tiene_capacidad = (cuenta[D.MAQUINAS] >= 4 and bool(v.video_url) and bool(v.capacidad_total))
        v.tiene_personal = cuenta[D.PERSONAL] >= 1 and v.permiso_fotos


def aprobar(v: Verificacion, revisor=None):
    ahora = timezone.now()
    v.estado, v.revisada, v.revisada_por, v.vence, v.nota = (
        Verificacion.Estado.APROBADA, ahora, revisor, ahora + timedelta(days=DIAS_SELLO), "")
    _marcar_sellos(v)
    v.save(update_fields=["estado", "revisada", "revisada_por", "vence", "nota",
                          "tiene_direccion", "tiene_capacidad", "tiene_personal", "tiene_identidad",
                          "tiene_trabajo", "tiene_ruc", "capacidad_total", "capacidad_detalle"])
    _avisar_en_chats(v, "✔ {n} ya está verificado. Ya pueden cerrar el trato.")


def rechazar(v: Verificacion, nota: str, revisor=None):
    v.estado, v.revisada, v.revisada_por = Verificacion.Estado.RECHAZADA, timezone.now(), revisor
    v.nota = (nota or "Revisa los documentos y vuelve a enviarlos.")[:300]
    v.save(update_fields=["estado", "revisada", "revisada_por", "nota"])
    _avisar_en_chats(v, "La verificación de {n} necesita una corrección. La revisa en «Mi ficha → Verificar» y la vuelve a enviar.")


def _avisar_en_chats(v: Verificacion, plantilla: str):
    """Avisa en las conversaciones con una propuesta pendiente que esperaban esta verificación."""
    dueno = v.dueno
    if not dueno:
        return
    from chat import realtime, servicios as chat_srv
    from chat.models import Conversacion, Propuesta
    convs = Conversacion.objects.filter(participantes__usuario_id=dueno.pk,
                                        propuestas__estado=Propuesta.Estado.PENDIENTE).distinct()
    for conv in convs:
        # con la propuesta, el chat abierto vuelve a pintar su tarjeta y «Acepto» se activa sin recargar
        chat_srv._sistema(conv, plantilla.format(n=chat_srv.nombre_de(dueno)),
                          propuesta=conv.propuestas.filter(estado=Propuesta.Estado.PENDIENTE).first())
        realtime.avisar(conv.pk)


# ---------- Para cerrar tratos ----------

def ficha_verificable(usuario):
    """La ficha de taller, maquinista o proveedor del usuario (o None si contrata: cliente, marca, tienda)."""
    if not usuario:
        return None
    perfil = usuario.perfiles.filter(activo=True, tipo__in=TIPOS_VERIFICABLES).select_related("verificacion").first()
    return perfil


def pendientes_para_trato(conv) -> list[dict]:
    """Quién de la conversación todavía tiene que verificarse para poder cerrar el trato.
    [{usuario, perfil (o None si no tiene ficha), nombre, estado}]"""
    from chat.servicios import nombre_de
    salida = []
    for p in conv.participantes.select_related("usuario"):
        u = p.usuario
        if u.is_staff:
            continue
        perfil = ficha_verificable(u)
        if perfil is None:
            if u.rol in ROLES_VERIFICABLES:
                salida.append({"usuario": u, "perfil": None, "nombre": nombre_de(u), "estado": "sin_ficha"})
            continue
        if vigente(perfil):
            continue
        v = getattr(perfil, "verificacion", None)
        salida.append({"usuario": u, "perfil": perfil, "nombre": nombre_de(u),
                       "estado": v.estado if v else Verificacion.Estado.BORRADOR,
                       "que": NOMBRE_TIPO.get(perfil.tipo, "su ficha")})
    return salida


def error_para_trato(conv, usuario) -> str | None:
    pend = pendientes_para_trato(conv)
    if not pend:
        return None
    partes = []
    for p in pend:
        quien = "Tú" if p["usuario"].pk == usuario.pk else p["nombre"]
        if p["estado"] == Verificacion.Estado.REVISION:
            partes.append(f"{quien}: la verificación está en revisión (te avisamos aquí apenas se apruebe).")
        elif p["usuario"].pk == usuario.pk:
            partes.append("Tú: verifica tu ficha en «Mi ficha → Verificar» (recibo, local y fotos; se hace una sola vez).")
        else:
            partes.append(f"{quien}: falta que verifique {p.get('que', 'su ficha')}.")
    return "Antes de cerrar el trato, cada taller, maquinista o proveedor debe estar verificado. " + " ".join(partes)


# ---------- Limpieza (Ley 29733) ----------

def borrar_documentos_revisados(dias: int = 30) -> int:
    """Borra los documentos de verificaciones revisadas hace más de `dias` días. Quedan solo las fotos de máquinas."""
    corte = timezone.now() - timedelta(days=dias)
    n = 0
    for v in Verificacion.objects.filter(revisada__lt=corte, docs_borrados=False,
                                         estado__in=[Verificacion.Estado.APROBADA, Verificacion.Estado.RECHAZADA]):
        for d in v.documentos.exclude(tipo__in=FOTOS_QUE_QUEDAN):
            d.archivo.delete(save=False)
            d.delete()
            n += 1
        if v.estado == Verificacion.Estado.APROBADA:
            Verificacion.objects.filter(pk=v.pk).update(docs_borrados=True)
    return n
