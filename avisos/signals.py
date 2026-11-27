from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def publicar_al_verificar(sender, instance, update_fields=None, **kwargs):
    """Claude 27-11-2026: si el celular quedó confirmado (admin, comando del bot), se publica su aviso en espera.
    Solo corre si se guardó ese campo (o un guardado completo) y si de verdad hay avisos en espera."""
    if not instance.celular_verificado or (update_fields is not None and "celular_verificado" not in update_fields):
        return
    from .models import Aviso
    if Aviso.objects.filter(autor=instance, estado=Aviso.Estado.ESPERA).exists():
        from .servicios import publicar_en_espera
        publicar_en_espera(instance)
