from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("sitio", "0025_configuracion_tiktok_council_and_more")]
    operations = [migrations.CreateModel(
        name="RecepcionBuzon",
        fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("destino", models.CharField(max_length=80)), ("origen_id", models.CharField(max_length=128)),
                ("estado", models.CharField(db_index=True, default="pendiente", max_length=20)),
                ("intentos", models.PositiveIntegerField(default=0)),
                ("actualizado", models.DateTimeField(default=django.utils.timezone.now)),
                ("detalle", models.CharField(blank=True, max_length=240)),
                ("tipo_objeto", models.CharField(blank=True, max_length=30)),
                ("objeto_id", models.PositiveBigIntegerField(blank=True, null=True))],
        options={"constraints": [models.UniqueConstraint(fields=("destino", "origen_id"), name="recepcion_buzon_destino_origen")]},
    )]
