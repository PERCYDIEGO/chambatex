"""Percy 09-12-2026: «o es mecánica o es automática, pero en el grupo de rectas». Los avisos con «Recta» suelta pasan a
mecánica (si su texto dijera automática ya habrían quedado en automática) y «Recta electrónica» se une a automática."""
from django.db import migrations


def adelante(apps, schema_editor):
    Aviso = apps.get_model("avisos", "Aviso")
    TipoMaquina = apps.get_model("directorio", "TipoMaquina")
    t = {x.slug: x for x in TipoMaquina.objects.filter(slug__in=["recta", "recta-mecanica", "recta-electronica", "recta-automatica"])}
    if "recta-automatica" in t and "recta-electronica" in t:
        Aviso.objects.filter(tipo_maquina=t["recta-electronica"]).update(tipo_maquina=t["recta-automatica"])
        TipoMaquina.objects.filter(pk=t["recta-electronica"].pk).update(activo=False)
    if "recta-mecanica" in t and "recta" in t:
        from directorio.maquinas import clasificar  # lee el texto con las reglas de modelo (Jack A4, DDL-9000…)
        for a in Aviso.objects.filter(tipo_maquina=t["recta"]).only("pk", "titulo", "detalle"):
            auto = "recta-automatica" in clasificar(f"{a.titulo} {a.detalle}")["tipos"] and "recta-automatica" in t
            Aviso.objects.filter(pk=a.pk).update(tipo_maquina=t["recta-automatica" if auto else "recta-mecanica"])


class Migration(migrations.Migration):
    dependencies = [("avisos", "0020_pedidovisto_foto"), ("directorio", "0034_fotos_trabajando_muestras")]
    operations = [migrations.RunPython(adelante, migrations.RunPython.noop)]
