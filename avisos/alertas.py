"""«Alerta al toque» para maquinistas: S/ 5 al mes (Percy 27-11-2026; rehecho el 14-12-2026, «okey»).

- Postular sigue gratis. El plan da: 1 resumen al día por WhatsApp con las chambas de su oficio y avisos en el celular
  durante el día (gratis: uno al día).
- El WhatsApp sale por LISTA DE DIFUSIÓN de WhatsApp Business: `manage.py resumen_alertas` manda cada mañana al Telegram
  del equipo el texto listo por oficio, y el equipo lo pega en la lista. Sin API de Meta ni costo por mensaje; uno por
  chamba costaría unos S/ 45 al mes por persona.
- No se vende hasta cargar el número en Admin → Configuración → «WhatsApp de las alertas» (si no, no se puede cumplir).
  Mientras tanto «Para ti» ofrece anotarse.
- Los celulares no van en el HTML ni en Telegram: solo en el Admin (Planes activos).

Antes este archivo usaba un modelo AlertaEnvio que nunca existió y nadie lo llamaba.
"""
from datetime import timedelta

from django.utils import timezone

PLAN_ALERTA = "alerta-al-toque"
DIAS_RENOVAR = 3
MAX_CHAMBAS = 6


def _vigentes():
    from .models import Suscripcion
    return (Suscripcion.objects.filter(plan__codigo=PLAN_ALERTA, vence__gt=timezone.now(), usuario__is_active=True)
            .select_related("plan", "usuario"))


def alerta_vigente(usuario):
    """La suscripción «Alerta al toque» vigente de esta cuenta (o None)."""
    if not getattr(usuario, "is_authenticated", False):
        return None
    return _vigentes().filter(usuario=usuario).order_by("-vence").first()


def plan_alerta():
    from .models import Plan
    return Plan.objects.filter(codigo=PLAN_ALERTA, activo=True).first()


def numero_alertas():
    from sitio.models import Configuracion
    return Configuracion.actual().whatsapp_alertas


def plan_en_venta():
    """El plan, solo si ya se puede cumplir: hay número desde el que salen los resúmenes."""
    return plan_alerta() if numero_alertas() else None


def estado(usuario, perfil):
    """Lo que «Para ti» le muestra al maquinista sobre la alerta."""
    from .models import Pago
    vigente = alerta_vigente(usuario)
    return {
        "vigente": vigente, "plan": plan_en_venta(), "precio": getattr(plan_alerta(), "precio", None), "numero": numero_alertas(),
        "renovar": bool(vigente and vigente.vence - timezone.now() <= timedelta(days=DIAS_RENOVAR)),
        "pago": Pago.objects.filter(usuario=usuario, plan__codigo=PLAN_ALERTA, estado=Pago.Estado.PENDIENTE).order_by("-creado").first(),
        "tiene_oficio": bool(perfil and perfil.oficios),
    }


def lista_de(usuario):
    """En qué lista de difusión va: la de su oficio principal (una sola, para no repetirle el mensaje)."""
    from sitio.novedades import perfil_de
    perfil = perfil_de(usuario)
    return perfil.oficios[0] if perfil and perfil.oficios else "Sin oficio"


def resumen(horas=24):
    """{oficio: {"personas": n, "chambas": n, "texto": mensaje listo}}, solo de oficios con alguien que pagó."""
    from directorio.models import Especialidad
    from sitio import recomendar
    from sitio.novedades import chambas_para
    personas = {}
    for s in _vigentes():
        personas.setdefault(lista_de(s.usuario), set()).add(s.usuario_id)
    slugs = dict(Especialidad.objects.values_list("nombre", "slug"))
    salida = {}
    for oficio, quienes in sorted(personas.items()):
        slug = slugs.get(oficio)
        items = chambas_para(recomendar.ampliar({slug}), timezone.now() - timedelta(hours=horas)) if slug else []
        salida[oficio] = {"personas": len(quienes), "chambas": len(items), "texto": _texto(oficio, items) if items else ""}
    return salida


def _texto(oficio, items):
    n = len(items)
    filas = "\n".join(f"• {i['titulo'][:80]} ({i['sub'].split(' · ')[-1]})\n  https://www.chambatex.pe{i['url']}" for i in items[:MAX_CHAMBAS])
    mas = f"\n\nY {n - MAX_CHAMBAS} más en https://www.chambatex.pe/para-ti/" if n > MAX_CHAMBAS else ""
    return (f"ChambaTex · {oficio}: {n} chamba{'s' if n != 1 else ''} nueva{'s' if n != 1 else ''} desde ayer\n\n{filas}{mas}\n\n"
            "Para dejar de recibirlo, responde BAJA.")


def cambios(horas=24):
    """Cuántos hay que agregar a las listas, sacar, o avisar que les vence."""
    from .models import Suscripcion
    ahora = timezone.now()
    de_alerta = Suscripcion.objects.filter(plan__codigo=PLAN_ALERTA)
    vigentes = set(_vigentes().values_list("usuario_id", flat=True))
    lejos = set(_vigentes().filter(vence__gt=ahora + timedelta(days=DIAS_RENOVAR)).values_list("usuario_id", flat=True))
    vencidos = set(de_alerta.filter(vence__lte=ahora, vence__gt=ahora - timedelta(hours=horas)).values_list("usuario_id", flat=True))
    return {"agregar": de_alerta.filter(creado__gt=ahora - timedelta(hours=horas), vence__gt=ahora).count(),
            "sacar": len(vencidos - vigentes), "por_vencer": len(vigentes - lejos)}
