from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("sitio", "0027_auditoria_embudo")]
    operations = [migrations.AddField(
        model_name="configuracion",
        name="facebook_enlace",
        field=models.URLField("Enlace de Facebook", max_length=200, blank=True, default="", db_default="",
                              help_text="Enlace a la página oficial de Facebook."),
    )]
