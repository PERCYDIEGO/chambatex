"""Los conteos de la portada y de zonas se refrescan apenas cambia una ficha."""
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from directorio.models import Perfil


@receiver([post_save, post_delete], sender=Perfil)
def limpiar_conteos(**kwargs):
    cache.delete_many(["guia:secciones", "guia:zonas", "guia:zonas_top", "pestanas", "pestanas:v5"])
