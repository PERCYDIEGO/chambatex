from django.conf import settings
from django.db.models.signals import post_delete as _post_delete
from django.dispatch import receiver as _receiver


@_receiver(_post_delete, sender="avisos.AvisoAdjunto")
def _borrar_archivo_adjunto(sender, instance, **kwargs):  # 03-12-2026: sin archivos huérfanos en Storage
    try:
        instance.archivo.delete(save=False)
    except Exception:
        pass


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
    from sitio.beneficios import otorgar_por_verificacion
    otorgar_por_verificacion(instance)


@receiver(post_save, sender="avisos.Aviso", dispatch_uid="avisos.espera_telegram")
def avisar_espera_telegram(sender, instance, created, **kwargs):
    """Claude 27-11-2026 (Percy «ok»): si un aviso queda esperando que confirmen el celular, avisa al equipo por Telegram
    con el enlace para confirmar la cuenta. Así no depende de que la persona escriba por WhatsApp. Sin celulares en el texto."""
    from .models import Aviso
    if not created or instance.estado != Aviso.Estado.ESPERA or not instance.autor_id:
        return
    from django.db import transaction
    from sitio.notificaciones import avisar_telegram, enlace_admin
    import html as _html
    enlace = enlace_admin("cuentas", "usuario", instance.autor_id)
    texto = (
        "⏳ <b>Aviso esperando confirmar celular</b>\n"
        f"📌 Aviso #{instance.pk} · {_html.escape(instance.get_tipo_display())}\n"
        f"«{_html.escape(instance.titulo[:60])}»\n"
        f"👤 Cuenta #{instance.autor_id}: confírmala y el aviso se publica solo\n"
        f"<a href=\"{_html.escape(enlace)}\">Confirmar la cuenta</a>"
    )
    transaction.on_commit(lambda: avisar_telegram(texto, boton=("Confirmar la cuenta", enlace), html=True))
