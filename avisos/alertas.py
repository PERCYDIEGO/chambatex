"""Alertas de avisos «busca personal» para maquinistas (Percy 27-11-2026: «okey todo eso»).

Regla de negocio (docs/PLAN_EMBUDO.md y memoria chambatex-monetizar-avisos-personal):
- Postular sigue gratis. Se cobra la RAPIDEZ: el maquinista con «Alerta al toque» (S/ 5 al mes) recibe un aviso
  apenas sale uno de su oficio.
- Si el taller que publica tiene un plan pagado, ChambaTex avisa a TODOS los maquinistas de ese oficio
  (beneficio del taller: «avisar a los que coinciden»).
- Entrega: WhatsApp Cloud API de Meta si hay credenciales (WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_PLANTILLA);
  si no, quedan en el Admin («Alertas por enviar») con un botón de WhatsApp para enviarlas a mano. El celular nunca
  va en el HTML público ni en Telegram (Telegram solo recibe el conteo).
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

PLAN_ALERTA = "alerta-al-toque"


def alerta_vigente(usuario):
    """La suscripción «Alerta al toque» vigente de esta cuenta (o None)."""
    from .models import Suscripcion
    if not getattr(usuario, "is_authenticated", False):
        return None
    return (Suscripcion.objects.filter(usuario=usuario, plan__codigo=PLAN_ALERTA, vence__gt=timezone.now())
            .select_related("plan").order_by("-vence").first())


def plan_alerta():
    from .models import Plan
    return Plan.objects.filter(codigo=PLAN_ALERTA, activo=True).first()


def _plano(texto):
    return re.sub(r"[^a-z0-9ñ]+", " ", (texto or "").lower()
                  .translate(str.maketrans("áéíóúü", "aeiouu"))).strip()


def oficios_del_aviso(aviso) -> set[int]:
    """Oficios que busca el aviso: los de la ficha del taller y los que se nombran en el texto."""
    from directorio.models import Especialidad
    ids = set()
    if aviso.perfil_id:
        ids |= set(aviso.perfil.busca_personal.values_list("id", flat=True))
    texto = f" {_plano(aviso.titulo)} {_plano(aviso.detalle)} "
    for e in Especialidad.objects.filter(activo=True):
        palabras = [e.nombre] + [s for s in (getattr(e, "sinonimos", "") or "").split(",")]
        for p in palabras:
            raiz = _plano(p)[:7]  # «remalladora/remallador/remalle», «rectista/recta»
            if len(raiz) >= 4 and f" {raiz}" in texto:
                ids.add(e.id)
                break
    return ids


def _taller_con_plan(aviso) -> bool:
    from . import servicios
    dueno = aviso.autor if aviso.autor_id else (aviso.perfil.dueno if aviso.perfil_id and aviso.perfil.dueno_id else None)
    return bool(dueno) and servicios.plan_pagado_vigente(dueno)


def crear_para(aviso) -> int:
    """Crea las alertas pendientes de un aviso. Idempotente (una por maquinista y aviso)."""
    from directorio.models import Perfil, Tipo
    from .models import AlertaEnvio, Aviso, Suscripcion
    if aviso.tipo != Aviso.Tipo.PERSONAL or not aviso.vigente:
        return 0
    oficios = oficios_del_aviso(aviso)
    if not oficios:
        return 0
    maquinistas = (Perfil.objects.filter(tipo=Tipo.MAQUINISTA, activo=True, dueno__isnull=False, dueno__is_active=True,
                                         dueno__celular_verificado=True)
                   .filter(Q(especialidad_id__in=oficios) | Q(otros_oficios__id__in=oficios)))
    if aviso.autor_id:
        maquinistas = maquinistas.exclude(dueno_id=aviso.autor_id)
    por_taller = _taller_con_plan(aviso)
    if not por_taller:
        con_alerta = Suscripcion.objects.filter(plan__codigo=PLAN_ALERTA, vence__gt=timezone.now()).values("usuario_id")
        maquinistas = maquinistas.filter(dueno_id__in=con_alerta)
    usuarios = set(maquinistas.values_list("dueno_id", flat=True).distinct())
    motivo = AlertaEnvio.Motivo.TALLER if por_taller else AlertaEnvio.Motivo.ALERTA
    nuevas = [AlertaEnvio(usuario_id=u, aviso=aviso, motivo=motivo) for u in usuarios]
    return len(AlertaEnvio.objects.bulk_create(nuevas, ignore_conflicts=True))


def texto_alerta(envio) -> str:
    from sitio.models import Configuracion
    a = envio.aviso
    zona = a.zona.nombre if a.zona_id else (a.perfil.zona.nombre if a.perfil_id and a.perfil.zona_id else "Lima")
    url = _url_aviso(a)
    return (f"🔔 {Configuracion.actual().nombre_sitio}: nuevo aviso de chamba en {zona}. "
            f"«{a.titulo[:80]}». Míralo y postula: {url}")


def _url_aviso(aviso) -> str:
    from django.conf import settings
    base = (getattr(settings, "SITIO_URL", "") or "https://chambatex.vercel.app").rstrip("/")
    if aviso.perfil_id and aviso.perfil.activo:
        return f"{base}{aviso.perfil.get_absolute_url()}#aviso-{aviso.pk}"
    return f"{base}/avisos/?tipo=personal#aviso-{aviso.pk}"


def enlace_whatsapp_manual(envio) -> str:
    """Solo para el Admin (equipo): abre WhatsApp con el mensaje listo para el maquinista."""
    return f"https://wa.me/51{envio.usuario.celular}?text={urllib.parse.quote(texto_alerta(envio))}"


def _enviar_cloud(envio) -> bool:
    token, telefono = os.environ.get("WHATSAPP_TOKEN", ""), os.environ.get("WHATSAPP_PHONE_ID", "")
    plantilla = os.environ.get("WHATSAPP_PLANTILLA", "")
    if not (token and telefono and plantilla):
        return False
    a = envio.aviso
    zona = a.zona.nombre if a.zona_id else (a.perfil.zona.nombre if a.perfil_id and a.perfil.zona_id else "Lima")
    cuerpo = {"messaging_product": "whatsapp", "to": f"51{envio.usuario.celular}", "type": "template",
              "template": {"name": plantilla, "language": {"code": "es"},
                           "components": [{"type": "body", "parameters": [
                               {"type": "text", "text": zona}, {"type": "text", "text": a.titulo[:80]},
                               {"type": "text", "text": _url_aviso(a)}]}]}}
    try:
        req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{telefono}/messages",
                                     json.dumps(cuerpo).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False


def entregar(limite=200) -> dict:
    """Envía las alertas pendientes por WhatsApp (API) o las deja para envío manual desde el Admin."""
    from sitio.notificaciones import avisar_telegram, enlace_admin
    from .models import AlertaEnvio
    pendientes = list(AlertaEnvio.objects.filter(enviado__isnull=True, canal="")
                      .select_related("usuario", "aviso__perfil__zona", "aviso__zona")[:limite])
    enviadas = manuales = 0
    ahora = timezone.now()
    for e in pendientes:
        if not e.aviso.vigente:
            AlertaEnvio.objects.filter(pk=e.pk).update(canal=AlertaEnvio.Canal.VENCIDO)
            continue
        if _enviar_cloud(e):
            AlertaEnvio.objects.filter(pk=e.pk).update(enviado=ahora, canal=AlertaEnvio.Canal.WHATSAPP)
            enviadas += 1
        else:
            AlertaEnvio.objects.filter(pk=e.pk).update(canal=AlertaEnvio.Canal.MANUAL)
            manuales += 1
    if manuales:  # Telegram: solo el conteo y el enlace al Admin, nunca celulares
        avisar_telegram(f"🔔 {manuales} alerta(s) de chamba para enviar a mano por WhatsApp: "
                        f"{enlace_admin('avisos', 'alertaenvio', 0).replace('/0/change/', '/?canal__exact=manual&enviado__isnull=True')}")
    return {"enviadas": enviadas, "manuales": manuales}


def procesar_recientes(horas=24) -> dict:
    """Para el comando programado: crea las alertas de los avisos de personal recientes y las entrega."""
    from .models import Aviso
    desde = timezone.now() - timedelta(hours=horas)
    creadas = 0
    for aviso in Aviso.vigentes().filter(tipo=Aviso.Tipo.PERSONAL, creado__gte=desde).select_related("perfil", "autor"):
        creadas += crear_para(aviso)
    return {"creadas": creadas, **entregar()}


def al_publicar(aviso) -> None:
    """Hook del formulario «Publicar aviso»: nunca rompe la publicación."""
    try:
        if crear_para(aviso):
            entregar()
    except Exception:
        pass
