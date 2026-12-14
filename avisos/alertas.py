"""«Alerta al toque» para maquinistas: S/ 5 al mes (Percy 27-11-2026; rehecho el 14-12-2026, «okey»).

- Postular sigue gratis. El plan da: 1 resumen al día por WhatsApp con las chambas de su oficio y avisos en el celular
  durante el día (gratis: uno al día).
- El WhatsApp sale por LISTA DE DIFUSIÓN de WhatsApp Business: `manage.py resumen_alertas` manda cada mañana al Telegram
  del equipo el texto listo por oficio, y el equipo lo pega en la lista. Sin API de Meta ni costo por mensaje; uno por
  chamba costaría unos S/ 45 al mes por persona.
- No se vende hasta cargar el número en Admin → Configuración → «WhatsApp de las alertas» (si no, no se puede cumplir).
  Mientras tanto «Para ti» ofrece anotarse.
- `Suscripcion.lista` guarda en qué lista lo puso el equipo (acciones del Admin en «Planes activos»): de ahí salen los
  pendientes de agregar, cambiar o sacar, aunque un día la PC no haya corrido.
- Los celulares no van en el HTML ni en Telegram: solo en el Admin (Planes activos).

Antes este archivo usaba un modelo AlertaEnvio que nunca existió y nadie lo llamaba.
"""
from datetime import timedelta

from django.utils import timezone

PLAN_ALERTA = "alerta-al-toque"
DIAS_RENOVAR = 3
MAX_CHAMBAS = 6


def alerta_vigente(usuario):
    """La suscripción «Alerta al toque» vigente de esta cuenta (o None)."""
    if not getattr(usuario, "is_authenticated", False):
        return None
    from .models import Suscripcion
    return (Suscripcion.objects.filter(usuario=usuario, plan__codigo=PLAN_ALERTA, vence__gt=timezone.now())
            .select_related("plan").order_by("-vence").first())


def plan_alerta():
    from .models import Plan
    return Plan.objects.filter(codigo=PLAN_ALERTA).first()


def prender_plan(si):
    from .models import Plan
    Plan.objects.filter(codigo=PLAN_ALERTA).exclude(activo=si).update(activo=si)


def numero_alertas():
    from sitio.models import Configuracion
    return Configuracion.actual().whatsapp_alertas


def plan_en_venta():
    """El plan, solo si ya se puede cumplir: hay número desde el que salen los resúmenes."""
    plan = plan_alerta() if numero_alertas() else None
    return plan if plan and plan.activo else None


def oficio_de(usuario, perfil=None):
    """El oficio principal: de ese sale su resumen (una sola lista, para no repetirle el mensaje). "" si ya no aplica."""
    from sitio.novedades import perfil_de
    if usuario.rol != "maquinista":
        return ""
    perfil = perfil or perfil_de(usuario)
    return perfil.oficios[0] if perfil and perfil.oficios else ""


def chambas_de(oficio, desde):
    from directorio.models import Especialidad
    from sitio import recomendar
    from sitio.novedades import chambas_para
    slug = Especialidad.objects.filter(nombre=oficio).values_list("slug", flat=True).first() if oficio else None
    return chambas_para(recomendar.ampliar({slug}), desde) if slug else []


def estado(usuario, perfil):
    """Lo que «Para ti» y la página de pago muestran sobre la alerta. None si no es para esta cuenta."""
    from .models import Pago
    vigente = alerta_vigente(usuario)
    if usuario.rol != "maquinista" and not vigente:
        return None
    plan = plan_en_venta()
    oficio = oficio_de(usuario, perfil)
    ultimo = Pago.objects.filter(usuario=usuario, plan__codigo=PLAN_ALERTA).order_by("-creado").first()
    en_venta = bool(plan and (not vigente or vigente.vence - timezone.now() <= timedelta(days=DIAS_RENOVAR)))
    return {
        "vigente": vigente, "plan": plan, "precio": getattr(plan_alerta(), "precio", None), "numero": numero_alertas(),
        "renovar": bool(vigente) and en_venta, "oficio": oficio,
        # council: no se vende si de su oficio no sale nada («pagué y no me llegó ni uno»)
        "semana": len(chambas_de(oficio, timezone.now() - timedelta(days=7))) if en_venta and oficio else 0,
        "pago": ultimo if ultimo and ultimo.estado == Pago.Estado.PENDIENTE else None,
        "rechazado": ultimo if ultimo and ultimo.estado == Pago.Estado.RECHAZADO else None,
    }


def falta_para_pagar(usuario, e):
    """Por qué todavía no puede pagar la alerta, o "" si puede. No se cobra lo que no se puede cumplir."""
    if usuario.rol != "maquinista":
        return "«Alerta al toque» es para maquinistas."
    if not e["plan"]:
        return "Todavía no abrimos «Alerta al toque». Anótate y te avisamos."
    if e["pago"]:
        return "Tu pago ya está en revisión."
    if e["vigente"] and not e["renovar"]:
        return "Ya tienes «Alerta al toque» activa."
    if not e["oficio"]:
        return "Primero marca tu oficio, para mandarte solo lo tuyo."
    if not e["semana"]:
        return f"Esta semana no salieron chambas de {e['oficio']}. Por ahora no te cobramos: te avisamos gratis en el celular."
    return ""


def personas():
    """Última suscripción de cada persona, con lo que el equipo tiene que hacer en las listas de WhatsApp."""
    from .models import Suscripcion
    ahora, ultimas = timezone.now(), {}
    for s in (Suscripcion.objects.filter(plan__codigo=PLAN_ALERTA).select_related("usuario", "plan").order_by("vence", "pk")):
        ultimas[s.usuario_id] = s  # la que vence más tarde manda: una renovación tapa a la vieja
    for s in ultimas.values():
        s.sigue = bool(s.vence and s.vence > ahora and not s.baja and s.usuario.is_active)
        s.oficio = oficio_de(s.usuario) if s.sigue else ""
        s.tarea = ("sacar" if s.lista else "") if not s.sigue else "revisar" if not s.oficio else \
            "agregar" if not s.lista else "cambiar" if s.lista != s.oficio else ""
    return ultimas


def resumen(desde):
    """{oficio: {"personas": n, "chambas": n, "texto": mensaje listo}}, solo de oficios con alguien que pagó."""
    grupos = {}
    for s in personas().values():
        if s.sigue and s.oficio:
            grupos[s.oficio] = grupos.get(s.oficio, 0) + 1
    salida = {}
    for oficio, n in sorted(grupos.items()):
        items = chambas_de(oficio, desde)
        salida[oficio] = {"personas": n, "chambas": len(items), "texto": _texto(oficio, items) if items else ""}
    return salida


def _texto(oficio, items):
    n = len(items)
    filas = "\n".join(f"• {i['titulo'][:80]} ({i['sub'].split(' · ')[-1]})\n  https://www.chambatex.pe{i['url']}" for i in items[:MAX_CHAMBAS])
    mas = f"\n\nY {n - MAX_CHAMBAS} más en https://www.chambatex.pe/para-ti/" if n > MAX_CHAMBAS else ""
    return (f"ChambaTex · {oficio}: {n} chamba{'s' if n != 1 else ''} nueva{'s' if n != 1 else ''}\n\n{filas}{mas}\n\n"
            "Para dejar de recibirlo, responde BAJA.")


def tareas():
    """Cuántos hay que agregar, cambiar de lista, sacar o revisar; sale del estado guardado, no de las últimas 24 h."""
    from collections import Counter
    todas = personas().values()
    limite = timezone.now() + timedelta(days=DIAS_RENOVAR)
    c = Counter(s.tarea for s in todas if s.tarea)
    return {**{t: c[t] for t in ("agregar", "cambiar", "sacar", "revisar")},
            "por_vencer": sum(1 for s in todas if s.sigue and s.vence <= limite)}
