from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sitio", "0025_configuracion_tiktok_council_and_more"),
        ("sitio", "0026_curso_leccion_gratis"),
    ]

    operations = [
        migrations.AlterField(
            model_name="pasoembudo",
            name="paso",
            field=models.CharField(
                choices=[
                    ("contenido", "Vio talleres o avisos"),
                    ("pidio_cuenta", "Le pidió cuenta (entrar)"),
                    ("registro", "Abrió «Crear cuenta»"),
                    ("paso2", "Creó su cuenta (paso 2: qué hace)"),
                    ("paso3", "Llegó al paso 3 (lo básico)"),
                    ("termino", "Terminó el paso 3"),
                    ("busqueda_util", "Vio resultados de búsqueda"),
                    ("detalle", "Abrió una ficha o un aviso"),
                    ("contacto", "Abrió un canal de contacto"),
                    ("pago_enviado", "Envió un comprobante"),
                ],
                max_length=20,
            ),
        ),
    ]
