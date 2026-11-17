"""Rubros de tienda y paso de los «proveedores» que en realidad venden (máquinas, telas, hilos, etiquetas) a Tiendas."""
from django.db import migrations
from django.utils.text import slugify

RUBROS = [("Máquinas de coser", "ph-gear", "maquina,maquinas,juki,siruba,kingter,remalladora,recta"),
          ("Repuestos y accesorios", "ph-nut", "repuesto,aguja,prensatela,motor"),
          ("Telas", "ph-stack", "tela,jersey,french terry,drill,denim,piqué,algodon"),
          ("Hilos", "ph-spiral", "hilo,hilos,cono"),
          ("Avíos", "ph-circles-four", "avios,botones,cierres,elastico,broches"),
          ("Etiquetas y marquillas", "ph-tag", "etiqueta,marquilla,hang tag"),
          ("Bolsas y empaques", "ph-shopping-bag", "bolsa,empaque,caja"),
          ("Maniquíes y mobiliario", "ph-person-simple", "maniqui,exhibidor,colgador")]
# servicio viejo de proveedor → rubro nuevo de tienda
PASO = {"venta-de-maquinas": ["maquinas-de-coser"], "hilos-e-insumos": ["hilos", "avios"],
        "etiquetas": ["etiquetas-y-marquillas"], "telas": ["telas"]}


def cargar(apps, schema_editor):
    Rubro, Servicio, Perfil = (apps.get_model("directorio", m) for m in ["Rubro", "Servicio", "Perfil"])
    for i, (n, ic, s) in enumerate(RUBROS):
        Rubro.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i, "icono": ic, "sinonimos": s})
    venta = set(PASO)
    for perfil in Perfil.objects.filter(tipo="proveedor").prefetch_related("servicios"):
        slugs = {s.slug for s in perfil.servicios.all()}
        if slugs and slugs <= venta:
            perfil.tipo = "tienda"
            perfil.save(update_fields=["tipo"])
            perfil.rubros.set(Rubro.objects.filter(slug__in=[r for s in slugs for r in PASO[s]]))
            perfil.servicios.clear()
    Servicio.objects.filter(slug__in=venta).update(activo=False)


def deshacer(apps, schema_editor):
    """Vuelve las tiendas a proveedores con el servicio equivalente a sus rubros."""
    Servicio, Perfil = apps.get_model("directorio", "Servicio"), apps.get_model("directorio", "Perfil")
    Servicio.objects.filter(slug__in=list(PASO)).update(activo=True)
    inverso = {r: s for s, rubros in PASO.items() for r in rubros}
    for perfil in Perfil.objects.filter(tipo="tienda").prefetch_related("rubros"):
        perfil.tipo = "proveedor"
        perfil.save(update_fields=["tipo"])
        perfil.servicios.set(Servicio.objects.filter(slug__in={inverso[r.slug] for r in perfil.rubros.all() if r.slug in inverso}))


class Migration(migrations.Migration):
    dependencies = [("directorio", "0004_rubro_alter_perfil_tipo_perfil_rubros")]
    operations = [migrations.RunPython(cargar, deshacer)]
