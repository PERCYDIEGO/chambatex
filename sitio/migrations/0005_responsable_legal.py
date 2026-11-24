from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('sitio', '0004_politica_datos_20261121'),
    ]

    operations = [
        migrations.AddField(
            model_name='configuracion',
            name='responsable_correo',
            field=models.EmailField(blank=True, max_length=254, verbose_name='Correo del responsable'),
        ),
        migrations.AddField(
            model_name='configuracion',
            name='responsable_domicilio',
            field=models.CharField(blank=True, max_length=200, verbose_name='Domicilio legal del responsable'),
        ),
        migrations.AddField(
            model_name='configuracion',
            name='responsable_nombre',
            field=models.CharField(blank=True, max_length=120, verbose_name='Nombre o razón social del responsable'),
        ),
        migrations.AddField(
            model_name='configuracion',
            name='responsable_ruc',
            field=models.CharField(blank=True, max_length=11, verbose_name='RUC del responsable'),
        ),
    ]
