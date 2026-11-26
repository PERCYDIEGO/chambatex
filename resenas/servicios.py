from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count

from directorio.models import PRIOR_PESO, PRIOR_PROMEDIO, Perfil

from .models import Reporte, Resena

REPORTES_PARA_REVISION = 3


@transaction.atomic
def recalcular(perfil_id: int) -> None:
    """Guarda en la ficha el resumen de sus reseñas publicadas (una sola consulta).
    Así el directorio ordena y muestra estrellas sin recalcular en cada visita."""
    Perfil.objects.select_for_update().filter(pk=perfil_id).first()  # dos reseñas a la vez no se pisan
    r = Resena.objects.publicadas().filter(perfil_id=perfil_id).aggregate(
        n=Count("id"), a=Avg("p1"), b=Avg("p2"), c=Avg("p3"), d=Avg("p4"))
    n = r["n"] or 0
    dims = [round(r[k] or 0, 2) for k in "abcd"]
    promedio = sum(dims) / 4 if n else 0
    orden = (PRIOR_PROMEDIO * PRIOR_PESO + promedio * n) / (PRIOR_PESO + n) if n else 0
    Perfil.objects.filter(pk=perfil_id).update(num_resenas=n, promedio=round(promedio, 2), promedios_dim=dims if n else [],
                                               puntaje_orden=round(orden, 4))


def puede_resenar(usuario, perfil) -> str | None:
    """Devuelve el motivo si no puede, o None si puede."""
    if not getattr(usuario, "is_authenticated", False):
        return "Entra con tu celular para escribir una reseña."
    if not (getattr(usuario, "celular_verificado", False) or getattr(usuario, "is_staff", False) or getattr(usuario, "is_superuser", False)):
        return "Confirma tu celular para escribir reseñas."
    if perfil.dueno_id == usuario.id:
        return "No puedes calificar tu propia ficha."
    return None


@transaction.atomic
def _hubo_trato(autor, perfil) -> bool:
    """Percy 25-11-2026: la reseña sale «Trato en ChambaTex» si cerraron una propuesta en el chat con el dueño."""
    from chat.servicios import hubo_trato
    return bool(perfil.dueno_id) and hubo_trato(autor, perfil.dueno)


def guardar(perfil, autor, relacion, puntos, texto) -> tuple[Resena, bool]:
    """Crea la reseña o actualiza la que ya tenía esa persona (una por ficha)."""
    resena, nueva = Resena.objects.update_or_create(
        perfil=perfil, autor=autor,
        defaults=dict(relacion=relacion, p1=puntos[0], p2=puntos[1], p3=puntos[2], p4=puntos[3], texto=texto.strip(),
                      con_trato=_hubo_trato(autor, perfil)))
    if not nueva:
        from django.utils import timezone
        resena.editado = timezone.now()
        resena.save(update_fields=["editado"])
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
