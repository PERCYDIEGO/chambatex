"""Si una reseña se borra por cualquier camino (p. ej. al eliminar la cuenta de su autor),
la ficha recalcula sus estrellas: si no, seguiría mostrando reseñas que ya no existen."""
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Resena


@receiver(post_delete, sender=Resena)
def recalcular_al_borrar(sender, instance, **kwargs):
    from .servicios import recalcular
    perfil_id = instance.perfil_id
    def despues():
        if _existe(perfil_id):
            with transaction.atomic():  # recalcular usa select_for_update: en PostgreSQL exige transacción
                recalcular(perfil_id)
    transaction.on_commit(despues)


def _existe(perfil_id):
    from directorio.models import Perfil
    return Perfil.objects.filter(pk=perfil_id).exists()
