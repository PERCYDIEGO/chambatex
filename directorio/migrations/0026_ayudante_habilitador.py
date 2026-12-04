# Percy 01-12-2026: «leads de ayudante o habilitador». El oficio se llamaba solo «Ayudante de costura» y nadie
# encontraba «habilitador». Mismo slug (no cambian enlaces ni filtros guardados), nombre y alias nuevos.
from django.db import migrations


def renombrar(apps, schema_editor):
    E = apps.get_model("directorio", "Especialidad")
    campos = {f.name for f in E._meta.get_fields()}
    for e in E.objects.filter(slug="ayudante-de-costura"):
        e.nombre = "Ayudante / habilitador"
        if "sinonimos" in campos:
            extra = [a for a in ("ayudante", "habilitador", "habilitadora", "habilitado", "habilitacion") if a not in (e.sinonimos or "")]
            e.sinonimos = ",".join(x for x in [(e.sinonimos or "").strip(","), *extra] if x)
        e.save()


def volver(apps, schema_editor):
    apps.get_model("directorio", "Especialidad").objects.filter(slug="ayudante-de-costura").update(nombre="Ayudante de costura")


class Migration(migrations.Migration):
    dependencies = [("directorio", "0025_servicio_cursos_costura")]
    operations = [migrations.RunPython(renombrar, volver)]
