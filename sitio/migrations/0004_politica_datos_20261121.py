import django.core.validators
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('sitio', '0003_lema_chambatex'),
    ]

    operations = [
        migrations.CreateModel(
            name='SolicitudDatos',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tipo', models.CharField(choices=[('acceso', 'Acceso a mis datos'), ('rectificacion', 'Rectificación'), ('cancelacion', 'Cancelación'), ('oposicion', 'Oposición')], max_length=20, verbose_name='qué quieres hacer')),
                ('nombre', models.CharField(max_length=80, verbose_name='tu nombre')),
                ('celular', models.CharField(blank=True, max_length=9, validators=[django.core.validators.RegexValidator('^9\\d{8}$', 'Escribe un celular de 9 dígitos que empiece con 9.')], verbose_name='celular')),
                ('correo', models.EmailField(blank=True, max_length=254, verbose_name='correo para responderte')),
                ('detalle', models.TextField(max_length=1000, verbose_name='detalle')),
                ('creado', models.DateTimeField(default=django.utils.timezone.now)),
                ('atendido', models.BooleanField(default=False, verbose_name='atendido')),
                ('respuesta', models.TextField(blank=True, verbose_name='respuesta del equipo')),
            ],
            options={
                'verbose_name': 'solicitud de datos',
                'verbose_name_plural': 'solicitudes de datos',
                'ordering': ['-creado'],
            },
        ),
    ]
