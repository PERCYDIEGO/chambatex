"""Percy 09-12-2026 («tengo 62 Juki automáticas en Hipertex»): se vuelve a leer cada recta (y cada máquina sin tipo) con la
misma regla de Hipertex: automática si dice electrónica, digital, motor incorporado, corta hilo… o si es un modelo
automático (DDL-9000/8000/7000, Jack A, Siruba DL7000); los modelos DDL-8700 o JK-8558 son rectas mecánicas."""
from django.db import migrations
from django.db.models import Q


def adelante(apps, schema_editor):
    from directorio.maquinas import clasificar, tipos_principales
    Aviso = apps.get_model("avisos", "Aviso")
    TipoMaquina = apps.get_model("directorio", "TipoMaquina")
    t = {x.slug: x for x in TipoMaquina.objects.filter(slug__in=["recta-mecanica", "recta-automatica"])}
    if len(t) < 2:
        return
    qs = Aviso.objects.filter(categoria="maquina").filter(
        Q(tipo_maquina__isnull=True) | Q(tipo_maquina__slug__in=["recta", "recta-mecanica", "recta-automatica"]))
    for a in qs.only("pk", "titulo", "detalle", "tipo_maquina_id"):
        principales = tipos_principales(clasificar(f"{a.titulo} {a.detalle}")["tipos"])
        nuevo = t.get(principales[0]) if principales else None
        if nuevo and nuevo.pk != a.tipo_maquina_id:
            Aviso.objects.filter(pk=a.pk).update(tipo_maquina=nuevo)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0022_grupo_cortadora")]
    operations = [migrations.RunPython(adelante, migrations.RunPython.noop)]
