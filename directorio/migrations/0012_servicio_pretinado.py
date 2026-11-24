from django.db import migrations


def cargar(apps, schema_editor):
    # Percy 19-11-2026: «servicio de pretinado y cerrado» salía como tienda de avíos (por la palabra «elástico»).
    Servicio = apps.get_model("directorio", "Servicio")
    Servicio.objects.get_or_create(slug="pretinado-y-multiaguja", defaults={
        "nombre": "Pretinado y multiaguja", "orden": 7, "icono": "ph-needle",
        "sinonimos": "pretina,pretinas,pretinado,elastico,multiaguja,3 cintas"})


class Migration(migrations.Migration):
    dependencies = [("directorio", "0011_whatsapp_anuncio")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
