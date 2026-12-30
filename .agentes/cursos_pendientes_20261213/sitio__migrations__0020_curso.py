# Migration for Curso model
from django.db import migrations

def adelante(apps, schema_editor):
    pass

def atras(apps, schema_editor):
    pass

class Migration(migrations.Migration):
    dependencies = [("sitio", "0019_previous")]
    operations = [
        migrations.CreateModel(
            name="Curso",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("nombre", models.CharField(max_length=100, verbose_name="nombre")),
                ("slug", models.SlugField(max_length=100, unique=True, verbose_name="slug")),
                ("tipo", models.CharField(max_length=20, choices=[("aprender-a-coser", "Aprende a coser"), ("tu-taller", "Tu taller"), ("crea-marca", "Crea tu marca")], verbose_name="tipo")),
                ("descripcion", models.TextField(blank=True, verbose_name="descripcion")),
                ("nivel", models.CharField(default="principiante", max_length=30, verbose_name="nivel")),
                ("lecciones", models.PositiveSmallIntegerField(default=8, verbose_name="lecciones")),
                ("horas_estimadas", models.PositiveSmallIntegerField(default=12, verbose_name="horas_estimadas")),
                ("activo", models.BooleanField(default=True, verbose_name="activo")),
                ("creado", models.DateTimeField(auto_now_add=True, verbose_name="creado")),
                ("actualizado", models.DateTimeField(auto_now=True, verbose_name="actualizado")),
            ],
            options={"verbose_name": "curso", "verbose_name_plural": "cursos", "ordering": ["tipo", "nombre"]},
        )
    ]