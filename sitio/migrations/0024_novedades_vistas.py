from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("sitio", "0020_whatsapp_alertas")]

    operations = [
        migrations.AddField(
            model_name="novedad",
            name="vistas",
            field=models.PositiveIntegerField(default=0, verbose_name="veces que abrió «Para ti»"),
        ),
    ]
