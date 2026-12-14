"""Percy 14-12-2026: las fichas y avisos del administrador salen siempre destacados (sin vencimiento)."""
from datetime import datetime, timezone as _tz

SIEMPRE = datetime(2099, 12, 31, tzinfo=_tz.utc)


def _es_superusuario(usuario_id):
    if not usuario_id:
        return False
    from cuentas.models import Usuario

    return Usuario.objects.filter(pk=usuario_id, is_superuser=True, is_active=True).exists()


def _destacar(sender, instance, dueno_id, **kwargs):
    if kwargs.get("raw"):
        return
    if getattr(instance, "destacado_hasta", None) == SIEMPRE:
        return
    if _es_superusuario(dueno_id):
        sender.objects.filter(pk=instance.pk).update(destacado_hasta=SIEMPRE)
        instance.destacado_hasta = SIEMPRE


def perfil_guardado(sender, instance, **kwargs):
    _destacar(sender, instance, instance.dueno_id, **kwargs)


def aviso_guardado(sender, instance, **kwargs):
    _destacar(sender, instance, instance.autor_id, **kwargs)


def conectar():
    from django.db.models.signals import post_save

    from avisos.models import Aviso
    from directorio.models import Perfil

    post_save.connect(perfil_guardado, sender=Perfil, dispatch_uid="admin_destacado_perfil")
    post_save.connect(aviso_guardado, sender=Aviso, dispatch_uid="admin_destacado_aviso")
