from datetime import datetime, time, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.urls import reverse
from django.utils import timezone

from cuentas.models import hash_celular
from directorio.models import PRIOR_PESO, PRIOR_PROMEDIO, RUTA_TIPO, Perfil

from .models import RecordatorioResena, Reporte, Resena

REPORTES_PARA_REVISION = 3
MAX_RECORDATORIOS = 2
RESPALDO_TRATO_DIAS = 90


@transaction.atomic
def recalcular(perfil_id: int) -> None:
    """Guarda en la ficha el resumen de sus reseñas publicadas (una sola consulta).
    Así el directorio ordena y muestra estrellas sin recalcular en cada visita."""
    Perfil.objects.select_for_update().filter(pk=perfil_id).first()  # dos reseñas a la vez no se pisan
    publicas = Resena.objects.publicadas().filter(perfil_id=perfil_id)
    r = publicas.aggregate(n=Count("id"), a=Avg("p1"), b=Avg("p2"), c=Avg("p3"), d=Avg("p4"),
                           nv=Count("id", filter=Q(con_trato=True)),
                           av=Avg("p1", filter=Q(con_trato=True)), bv=Avg("p2", filter=Q(con_trato=True)),
                           cv=Avg("p3", filter=Q(con_trato=True)), dv=Avg("p4", filter=Q(con_trato=True)))
    n, nv = r["n"] or 0, r["nv"] or 0
    dims = [round(r[k] or 0, 2) for k in "abcd"]
    promedio = sum(dims) / 4 if n else 0
    dims_v = [round(r[k] or 0, 2) for k in ("av", "bv", "cv", "dv")]
    promedio_v = sum(dims_v) / 4 if nv else 0
    # Las reseñas con trato cerrado en ChambaTex pesan el doble al ordenar; las demás siguen contando.
    orden = (PRIOR_PROMEDIO * PRIOR_PESO + promedio * n + promedio_v * nv) / (PRIOR_PESO + n + nv) if n else 0
    Perfil.objects.filter(pk=perfil_id).update(
        num_resenas=n, promedio=round(promedio, 2), promedios_dim=dims if n else [],
        num_verificadas=nv, promedio_verificado=round(promedio_v, 2),
        puntaje_orden=round(orden, 4))


def puede_resenar(usuario, perfil, dispositivo_ids=None) -> str | None:
    """Devuelve el motivo si no puede, o None si puede.

    `dispositivo_ids` son las cuentas que ese navegador ya recordó (cuentas/dispositivo.py): así una misma
    persona no cambia de cuenta para calificar dos veces ni una cuenta reciente reseña varias fichas en un día.
    """
    if not usuario.is_authenticated:
        return "Entra con tu celular para escribir una reseña."
    if not (usuario.celular_verificado or usuario.is_staff or usuario.is_superuser):
        return "Confirma tu celular para escribir reseñas."
    if perfil.dueno_id == usuario.id:
        return "No puedes calificar tu propia ficha."
    if getattr(perfil, "celular_huella", "") and perfil.celular_huella == hash_celular(usuario.celular):
        return "Esta ficha parece tuya. Reclámala en vez de calificarla."
    otros = [i for i in (dispositivo_ids or []) if i != usuario.id]
    if otros:
        if Resena.objects.filter(perfil=perfil, autor_id__in=otros).exists():
            return "Otra cuenta de este dispositivo ya calificó esta ficha."
        ahora = timezone.now()
        if (ahora - usuario.creado < timedelta(hours=48)
                and Resena.objects.filter(autor_id__in=otros, creado__gte=ahora - timedelta(hours=24)).count() >= 2):
            return "Tu cuenta es reciente y desde este dispositivo ya calificaron varias fichas hoy."
    return None


def _propuesta_de(autor, perfil):
    """Solo verifica el trato de ESTA ficha, no cualquier propuesta aceptada entre dos personas."""
    from chat.models import Propuesta

    if not autor.is_authenticated or not perfil.dueno_id or perfil.dueno_id == autor.id:
        return None
    desde = timezone.now() - timedelta(days=RESPALDO_TRATO_DIAS)
    recordatorio = (RecordatorioResena.objects
                    .filter(perfil=perfil, destinatario=autor, propuesta__estado=Propuesta.Estado.ACEPTADA,
                            propuesta__respondida__gte=desde)
                    .order_by("-propuesta__respondida").values_list("propuesta_id", flat=True).first())
    if recordatorio:
        return Propuesta.objects.filter(pk=recordatorio).first()
    return (Propuesta.objects
            .filter(estado=Propuesta.Estado.ACEPTADA, respondida_por=autor, conversacion__perfil=perfil,
                    respondida__gte=desde)
            .order_by("-respondida").first())


def guardar(perfil, autor, relacion, puntos, texto, dispositivo_ids=None) -> tuple[Resena, bool]:
    """Crea la reseña o actualiza la que ya tenía esa persona (una por ficha)."""
    motivo = puede_resenar(autor, perfil, dispositivo_ids)
    if motivo:
        raise PermissionError(motivo)
    propuesta = _propuesta_de(autor, perfil)
    resena, nueva = Resena.objects.update_or_create(
        perfil=perfil, autor=autor,
        defaults=dict(relacion=relacion, p1=puntos[0], p2=puntos[1], p3=puntos[2], p4=puntos[3], texto=texto.strip(),
                      con_trato=bool(propuesta), propuesta=propuesta))
    if not nueva:
        resena.editado = timezone.now()
        resena.save(update_fields=["editado"])
    RecordatorioResena.objects.filter(perfil=perfil, destinatario=autor).update(activo=False)
    transaction.on_commit(lambda: recalcular(perfil.pk))
    return resena, nueva


@transaction.atomic
def borrar(resena) -> None:
    perfil_id = resena.perfil_id
    resena.delete()
    transaction.on_commit(lambda: recalcular(perfil_id))


@transaction.atomic
def reportar(resena, usuario, motivo, detalle="") -> None:
    Reporte.objects.get_or_create(resena=resena, usuario=usuario, defaults={"motivo": motivo, "detalle": detalle[:300]})
    if resena.reportes.filter(resuelto=False).count() >= REPORTES_PARA_REVISION and resena.estado == Resena.Estado.PUBLICADA:
        resena.estado = Resena.Estado.EN_REVISION
        resena.save(update_fields=["estado"])
        transaction.on_commit(lambda: recalcular(resena.perfil_id))


@transaction.atomic
def moderar(resenas, estado) -> None:
    perfiles = set()
    for r in resenas:
        r.estado = estado
        r.save(update_fields=["estado"])
        r.reportes.update(resuelto=True)
        perfiles.add(r.perfil_id)
    transaction.on_commit(lambda: [recalcular(p) for p in perfiles])


@transaction.atomic
def programar_recordatorio(prop) -> RecordatorioResena | None:
    """Al cerrar un trato, agenda el primer aviso para el día después de la entrega.

    La ficha a calificar es la de la contraparte de quien aceptó, nunca la del propio dueño.
    """
    from chat.servicios import perfil_a_resenar

    autor, cliente = prop.autor, prop.respondida_por
    if not autor or not cliente or autor.id == cliente.id:
        return None
    perfil = perfil_a_resenar(prop, cliente)
    if not perfil:
        return None
    if prop.fecha_entrega:
        zona = timezone.get_current_timezone()
        base = datetime.combine(prop.fecha_entrega, time.min, tzinfo=zona)
    else:
        base = prop.respondida or timezone.now()
    cuando = base + timedelta(days=1)
    if cuando < timezone.now():
        cuando = timezone.now()
    rec, creado = RecordatorioResena.objects.get_or_create(
        propuesta=prop, defaults={"perfil": perfil, "destinatario": cliente, "programado_para": cuando})
    if not creado and (rec.perfil_id != perfil.id or rec.destinatario_id != cliente.id):
        rec.perfil, rec.destinatario = perfil, cliente
        rec.save(update_fields=["perfil", "destinatario"])
    return rec


def pendientes_de(usuario, ahora=None) -> int:
    """Cuenta solo avisos ya debidos: el día anterior a la entrega todavía no se pide."""
    if not getattr(usuario, "is_authenticated", False):
        return 0
    ahora = ahora or timezone.now()
    qs = RecordatorioResena.objects.filter(
        destinatario=usuario, activo=True).filter(Q(programado_para__lte=ahora) | Q(enviados__gte=1))
    ids = set(qs.values_list("perfil_id", flat=True))
    if not ids:
        return 0
    ya = set(Resena.objects.filter(autor=usuario, perfil_id__in=ids).values_list("perfil_id", flat=True))
    return len(ids - ya)


def enviar_recordatorios(ahora=None) -> int:
    """Avisa en el chat (máx. 2 veces) con enlace pulsable. Devuelve cuántos avisos se enviaron."""
    ahora = ahora or timezone.now()
    from chat.models import Mensaje

    enviados, resumen = 0, []
    qs = (RecordatorioResena.objects.select_related("propuesta__conversacion", "perfil", "destinatario")
          .filter(activo=True, programado_para__lte=ahora))
    for aviso in qs:
        with transaction.atomic():
            rec = (RecordatorioResena.objects.select_for_update()
                   .filter(pk=aviso.pk, activo=True).first())
            if not rec:
                continue
            if (rec.enviados >= MAX_RECORDATORIOS
                    or Resena.objects.filter(perfil=rec.perfil, autor=rec.destinatario).exists()):
                rec.activo = False
                rec.save(update_fields=["activo"])
                continue
            numero = rec.enviados + 1
            url = (settings.SITIO_URL.rstrip("/")
                   + reverse("resenas:escribir", args=[RUTA_TIPO[rec.perfil.tipo], rec.perfil.slug]))
            texto = (f"Aviso {numero}/{MAX_RECORDATORIOS} · Tu opinión sobre {rec.perfil.nombre} ayuda a otros. "
                     f"Escribe tu reseña aquí: {url}")
            if not Mensaje.objects.filter(conversacion=rec.propuesta.conversacion, propuesta=rec.propuesta,
                                          tipo=Mensaje.Tipo.SISTEMA, texto=texto).exists():
                Mensaje.objects.create(conversacion=rec.propuesta.conversacion, propuesta=rec.propuesta,
                                       tipo=Mensaje.Tipo.SISTEMA, texto=texto)
                rec.propuesta.conversacion.save(update_fields=["actualizado"])
            rec.enviados = numero
            rec.ultimo_en = ahora
            if numero >= MAX_RECORDATORIOS:
                rec.activo = False
            else:
                rec.programado_para = ahora + timedelta(days=7)
            rec.save(update_fields=["enviados", "ultimo_en", "programado_para", "activo"])
            enviados += 1
            resumen.append(f"- aviso {rec.pk}: {numero}/{MAX_RECORDATORIOS}")
    if resumen:
        from sitio.notificaciones import avisar_telegram
        avisar_telegram(f"Reseñas pendientes en ChambaTex: {enviados} aviso(s) enviado(s).\n"
                        + "\n".join(resumen[:20]))
    return enviados
