from django.db import migrations

# Percy 21-12-2026: las 3 redes del pie. Se editan en el admin; aquí solo se llena lo que esté vacío.
REDES = {
    "facebook_enlace": "https://www.facebook.com/profile.php?id=100075436767104",
    "tiktok_enlace": "https://www.tiktok.com/@chamba.tex",
    "whatsapp_soporte": "982878896",
}


def llenar(apps, schema_editor):
    filas = apps.get_model("sitio", "Configuracion").objects.using(schema_editor.connection.alias)
    for campo, valor in REDES.items():
        filas.filter(**{campo: ""}).update(**{campo: valor})


class Migration(migrations.Migration):
    dependencies = [("sitio", "0028_configuracion_facebook_enlace")]
    operations = [migrations.RunPython(llenar, migrations.RunPython.noop)]
