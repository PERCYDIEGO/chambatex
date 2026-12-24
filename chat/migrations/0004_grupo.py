from django.db import migrations, models


TITULO = "Gamarra al toque"
PREGUNTAS = (
    "¿Qué revisas antes de comprar una recta industrial de segunda?",
    "¿Cuánto cobras por armar un polo básico en un lote de 100 unidades?",
    "¿Qué gramaje de jersey recomiendas para polos de verano?",
    "¿Qué prueba de costura haces antes de contratar a una remallista?",
    "Muestra tu trabajo: ¿qué prenda terminaste y qué detalle te quedó mejor?",
    "¿Qué aguja usas para que la lycra no salte puntadas?",
    "¿Cuánto sumas al armado de un buzo con cierre y bolsillos?",
    "¿Cómo pruebas si el rib recupera su forma antes de comprar un rollo?",
    "¿Cómo organizas el destajo cuando entregas por tallas?",
    "Muestra tu trabajo: ¿cómo resolviste un cuello o acabado difícil?",
)


def crear_grupo(apps, schema_editor):
    apps.get_model("chat", "Conversacion").objects.using(schema_editor.connection.alias).create(
        tipo="grupo", titulo=TITULO, publico=False, preguntas="\n".join(PREGUNTAS),
    )


def quitar_grupo(apps, schema_editor):
    grupo = apps.get_model("chat", "Conversacion").objects.using(schema_editor.connection.alias).filter(
        tipo="grupo", titulo=TITULO,
    ).order_by("pk").first()
    if grupo:
        grupo.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("chat", "0003_chat_propuestas"),
        ("avisos", "0029_aviso_desde_grupo"),
        ("comunidad", "0002_initial"),
    ]

    operations = [
        migrations.AddField("conversacion", "publico", models.BooleanField(default=False, db_default=False)),
        migrations.AddField("conversacion", "preguntas", models.TextField(blank=True, db_default="")),
        migrations.AddField("conversacion", "pregunta_fecha", models.DateField(null=True, blank=True, db_default=None)),
        migrations.AddField("conversacion", "pregunta_n", models.PositiveIntegerField(default=0, db_default=0)),
        migrations.AddField("conversacion", "ia_mes", models.CharField(max_length=7, blank=True, db_default="")),
        migrations.AddField("conversacion", "ia_usos", models.PositiveIntegerField(default=0, db_default=0)),
        migrations.AddField("participante", "faltas", models.PositiveSmallIntegerField(default=0, db_default=0)),
        migrations.AddField("participante", "falta_en", models.DateTimeField(null=True, blank=True, db_default=None)),
        migrations.AddField("participante", "silenciado_hasta", models.DateTimeField(null=True, blank=True, db_default=None)),
        migrations.AddField("participante", "expulsado", models.BooleanField(default=False, db_default=False)),
        migrations.AlterField("mensaje", "tipo", models.CharField(
            max_length=10, default="texto", db_default="texto",
            choices=[("texto", "Mensaje"), ("propuesta", "Propuesta"), ("sistema", "Aviso del chat"),
                     ("aviso", "Aviso"), ("pregunta", "Pregunta")],
        )),
        migrations.AddField("mensaje", "aviso", models.ForeignKey(
            "avisos.aviso", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensajes_grupo")),
        migrations.AddField("mensaje", "post", models.ForeignKey(
            "comunidad.post", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensajes_grupo")),
        migrations.AddField("mensaje", "respuesta", models.OneToOneField(
            "comunidad.respuesta", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensaje_grupo")),
        migrations.AddField("mensaje", "responde_a", models.ForeignKey(
            "chat.mensaje", null=True, blank=True, db_default=None, on_delete=models.SET_NULL, related_name="contestaciones")),
        migrations.RunPython(crear_grupo, quitar_grupo),
    ]
