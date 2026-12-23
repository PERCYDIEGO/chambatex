"""Lección gratis de muestra (Percy 14-12-2026): el temario se ve, las clases se desbloquean al abrir el curso,
pero la primera lección del primer curso es gratis para enganchar. Texto propio de ChambaTex."""
from django.db import migrations, models

TITULO = "Partes de la máquina y seguridad"
TEXTO = """## Antes de enhebrar: conoce lo que vas a tocar
Una máquina de coser recta tiene pocas partes y todas hacen algo. Si las reconoces, el resto del curso se vuelve fácil.

## Las partes que usarás siempre
- Aguja: la que perfora la tela. Se cambia cuando está chueca o sin punta.
- Prensatelas: la pieza que sujeta la tela contra la máquina mientras coses.
- Placa de aguja: la plancha con un hueco por donde baja la aguja. Debajo están los dientes que jalan la tela.
- Volante: la rueda del costado derecho. Girarlo hacia ti sube y baja la aguja a mano.
- Palanca del prensatelas: sube y baja el prensatelas. Siempre se enhebra con el prensatelas arriba.
- Selector de puntada y largo: eliges recta o zigzag y qué tan larga sale la puntada.
- Pedal: tú controlas la velocidad con el pie. Empieza siempre despacio.

## Seguridad en 5 reglas
1. Desenchufa la máquina o apágala al cambiar aguja, enhebrar o limpiar.
2. Mantén los dedos a más de dos dedos de distancia de la aguja.
3. No jales ni empujes la tela con fuerza: deja que los dientes la lleven.
4. Cose con buena luz y sentado con la espalda recta.
5. Al terminar, baja el prensatelas y deja la aguja arriba.

## Practica ahora, sin hilo
Con la máquina apagada, gira el volante hacia ti y mira cómo sube y baja la aguja. Sube y baja la palanca del prensatelas. Ubica el selector de puntada. Si puedes señalar las 7 partes sin mirar esta lista, ya terminaste la lección.

## Lo que sigue
En la siguiente clase aprenderás a enhebrar la máquina paso a paso. Esa y las demás clases se abren cuando empiece el curso: pide tu aviso y entras apenas abra."""


def poner(apps, schema_editor):
    Curso = apps.get_model("sitio", "Curso")
    Curso.objects.filter(slug="aprende-a-coser", muestra="").update(muestra_titulo=TITULO, muestra=TEXTO)


class Migration(migrations.Migration):
    dependencies = [("sitio", "0025_unir_para_ti_y_vistas")]
    operations = [
        migrations.AddField("curso", "muestra_titulo", models.CharField("título de la lección gratis", max_length=80, blank=True)),
        migrations.AddField("curso", "muestra", models.TextField("lección gratis", blank=True,
                            help_text="Se ve completa sin pagar, para enganchar. «## » es un subtítulo, «- » una viñeta, «1. » un paso.")),
        migrations.RunPython(poner, migrations.RunPython.noop),
    ]
