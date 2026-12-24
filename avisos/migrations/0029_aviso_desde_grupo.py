from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("avisos", "0028_ropa_por_mayor")]

    operations = [
        migrations.AddField("aviso", "desde_grupo", models.BooleanField(default=False, db_default=False)),
    ]
