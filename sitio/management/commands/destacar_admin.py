from django.core.management.base import BaseCommand

from sitio.destacado_admin import SIEMPRE


class Command(BaseCommand):
    help = "Deja destacadas siempre las fichas y avisos de los administradores (Percy 14-12-2026)."

    def handle(self, *args, **opts):
        from avisos.models import Aviso
        from cuentas.models import Usuario
        from directorio.models import Perfil

        ids = list(Usuario.objects.filter(is_superuser=True, is_active=True).values_list("id", flat=True))
        n1 = Perfil.objects.filter(dueno_id__in=ids).update(destacado_hasta=SIEMPRE)
        n2 = Aviso.objects.filter(autor_id__in=ids).update(destacado_hasta=SIEMPRE)
        self.stdout.write(f"Fichas destacadas: {n1}. Avisos destacados: {n2}.")
