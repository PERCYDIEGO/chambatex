"""Deja lista una base en la nube (Supabase): tablas, caché, buckets de fotos y los datos reales.

Uso (desde la PC, apuntando a la base de Supabase):
    set DATABASE_URL=postgresql://...      (conexión «session pooler», puerto 5432)
    set SUPABASE_URL=https://<ref>.supabase.co
    set SUPABASE_SERVICE_KEY=...
    python manage.py preparar_nube --datos datos\nube_datos.json

Se puede correr varias veces: solo carga los datos si la base todavía no tiene fichas.
"""
from django.conf import settings
from django.core.management import BaseCommand, CommandError, call_command


class Command(BaseCommand):
    help = "Prepara la base de Supabase: migraciones, tabla de caché, buckets y datos iniciales."

    def add_arguments(self, parser):
        parser.add_argument("--datos", help="JSON de dumpdata con fichas y catálogos (vive en datos/, nunca en git)")

    def handle(self, *args, datos=None, **opts):
        if not settings.ES_POSTGRES:
            raise CommandError("DATABASE_URL no apunta a PostgreSQL: esto es para la base de la nube.")
        if settings.DB_SCHEMA:
            from django.db import connection
            with connection.cursor() as c:
                c.execute(f'CREATE SCHEMA IF NOT EXISTS "{settings.DB_SCHEMA}"')
            self.stdout.write(f"0/4 Esquema «{settings.DB_SCHEMA}» listo")
        self.stdout.write("1/4 Migraciones…")
        call_command("migrate", interactive=False, verbosity=0)
        self.stdout.write("2/4 Tabla de caché…")
        call_command("createcachetable", "chambatex_cache", verbosity=0)
        self.stdout.write("3/4 Buckets de fotos…")
        if settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY:
            from sitio.almacen_supabase import crear_buckets
            for linea in crear_buckets():
                self.stdout.write("    " + linea)
        else:
            self.stdout.write("    (sin SUPABASE_URL/SUPABASE_SERVICE_KEY: se omite)")
        self.stdout.write("4/4 Datos…")
        from directorio.models import Perfil
        if Perfil.objects.exists():
            self.stdout.write(f"    ya hay {Perfil.objects.count()} fichas: no se cargan de nuevo")
        elif datos:
            # las migraciones siembran catálogos con otros ids: se vacían y entran los de la PC tal cual
            from django.apps import apps
            from django.db import transaction
            orden = ["directorio.MaquinaPerfil", "directorio.Perfil", "guia.Articulo", "avisos.Plan", "directorio.Rubro",
                     "directorio.TipoMaquina", "directorio.Servicio", "directorio.Especialidad", "directorio.Prenda",
                     "directorio.Zona", "sitio.Configuracion"]
            with transaction.atomic():
                for etiqueta in orden:
                    apps.get_model(etiqueta).objects.all().delete()
                call_command("loaddata", datos, verbosity=1)
            self._secuencias()
            self.stdout.write(f"    cargadas {Perfil.objects.count()} fichas")
        else:
            self.stdout.write("    sin --datos: base vacía")
        self.stdout.write(self.style.SUCCESS("Listo."))

    def _secuencias(self):
        """Tras loaddata con ids fijos, PostgreSQL debe seguir contando desde el id más alto."""
        from io import StringIO
        from django.apps import apps
        from django.db import connection
        etiquetas = [a.label for a in apps.get_app_configs()]
        sql = StringIO()
        call_command("sqlsequencereset", *etiquetas, stdout=sql, no_color=True)
        with connection.cursor() as c:
            c.execute(sql.getvalue())
