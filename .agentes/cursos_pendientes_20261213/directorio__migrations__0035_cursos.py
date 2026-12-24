# Percy 09-12-2026: sección /cursos/ con 3 rutas (Aprende a coser, Tu taller, Crea tu marca).
from django.db import migrations


def adelante(apps, schema_editor):
    from directorio.models import Servicio, Rubro
    # Crear el servicio "Cursos de costura"
    Servicio.objects.get_or_create(
        slug="cursos-de-costura",
        defaults={
            "nombre": "Cursos de costura",
            "icono": "ph-book-open",
            "orden": 200,
            "sinonimos": "curso de costura,clases de costura,academia de costura,enseño a coser,capacitacion en costura",
        },
    )
    # Crear Rubro para tiendas que vendan cursos
    Rubro.objects.get_or_create(
        nombre="Cursos de costura",
        slug="cursos-de-costura",
        defaults={"icono": "ph-book-open"},
    )


def atras(apps, schema_editor):
    from directorio.models import Servicio, Rubro
    Servicio.objects.filter(slug="cursos-de-costura", proveedores__isnull=True).delete()
    Rubro.objects.filter(nombre="Cursos de costura", slug="cursos-de-costura").delete()


class Migration(migrations.Migration):
    dependencies = [("directorio", "0034_fotos_trabajando_muestras")]
    operations = [migrations.RunPython(adelante, atras)]