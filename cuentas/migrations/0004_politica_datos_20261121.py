from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cuentas', '0003_alter_usuario_rol'),
    ]

    operations = [
        migrations.AddField(
            model_name='usuario',
            name='privacidad_version',
            field=models.CharField(blank=True, max_length=16, verbose_name='versión aceptada'),
        ),
    ]
