# Percy 29-11-2026: «también podríamos ofrecer cursos de costura y técnicos de máquinas».
# Nuevo servicio «Cursos de costura» (academias e instructores) y más formas de buscar al técnico.
from django.db import migrations

CURSO = {"nombre": "Cursos de costura", "slug": "cursos-de-costura", "icono": "ph-book-open", "orden": 140,
         "sinonimos": "curso de costura,clases de costura,academia de costura,enseño a coser,capacitacion en costura"}
TECNICO_EXTRA = "reparo maquinas,reparacion de maquinas,servicio tecnico de maquinas"


def adelante(apps, schema_editor):
    Servicio = apps.get_model("directorio", "Servicio")
    Servicio.objects.get_or_create(slug=CURSO["slug"], defaults={k: v for k, v in CURSO.items() if k != "slug"})
    t = Servicio.objects.filter(slug="tecnico-de-maquinas").first()
    if t:
        actuales = [s.strip() for s in (t.sinonimos or "").split(",") if s.strip()]
        for s in TECNICO_EXTRA.split(","):
            if s not in actuales:
                actuales.append(s)
        t.sinonimos = ",".join(actuales)[:200]
        t.save(update_fields=["sinonimos"])


def atras(apps, schema_editor):
    apps.get_model("directorio", "Servicio").objects.filter(slug=CURSO["slug"], proveedores__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("directorio", "0024_tipos_maquina_detallados")]
    operations = [migrations.RunPython(adelante, atras)]
