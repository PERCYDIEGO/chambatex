"""Percy 27-11-2026: tipos de máquina detallados para el filtro de /maquinas/ (se editan luego en el Admin)."""
from django.db import migrations

# (slug, nombre, padre, orden, sinónimos)
TIPOS = [
    ("recta-mecanica", "Recta mecánica", "recta", 1, "embrague,clutch,motor de embrague,mecanica"),
    ("recta-electronica", "Recta electrónica (ahorradora)", "recta", 2, "ahorradora,servo,motor directo,direct drive,electronica"),
    ("recta-automatica", "Recta automática (corta hilo)", "recta", 3, "automatica,cortahilo,corta hilo,computarizada,plana automatica"),
    ("remalladora-3-hilos", "Remalladora 3 hilos", "remalladora", 11, "3 hilos,overlock"),
    ("remalladora-4-hilos", "Remalladora 4 hilos (mellicera)", "remalladora", 12, "4 hilos,mellicera,mellisera,millesera"),
    ("remalladora-5-hilos", "Remalladora 5 hilos (puntada de seguridad)", "remalladora", 13, "5 hilos,puntada de seguridad,camisera"),
    ("cerradora", "Cerradora de codo (pata de gallo)", None, 25, "cerradora,pata de gallo,codo,brazo"),
    ("multiagujas", "Multiagujas", None, 26, "multiaguja,multiagujas,elastiquera,pretinadora multiaguja"),
    ("familiar", "Familiar o casera", None, 90, "casera,domestica,familiar,singer de pedal"),
    ("repuestos-y-motores", "Repuestos y motores", None, 95, "repuesto,repuestos,motor,motores,piezas,prensatela"),
]
SINONIMOS_PADRE = {"recta": "plana,1 aguja,una aguja,recta industrial", "remalladora": "remalle,remalladora,overlock,fileteadora",
                   "recubridora": "recubierto,recubridora,cover", "cortadora-vertical": "cortadora,pulgadas,cuchilla vertical",
                   "cortadora-circular": "circular,disco"}


def crear(apps, schema_editor):
    T = apps.get_model("directorio", "TipoMaquina")
    for slug, sin in SINONIMOS_PADRE.items():
        T.objects.filter(slug=slug, sinonimos="").update(sinonimos=sin)
    for slug, nombre, padre, orden, sin in TIPOS:
        p = T.objects.filter(slug=padre).first() if padre else None
        obj, creado = T.objects.get_or_create(slug=slug, defaults={"nombre": nombre, "orden": orden, "sinonimos": sin, "padre": p})
        if not creado and obj.padre_id is None and p:
            obj.padre = p
            obj.save(update_fields=["padre"])
    # los padres quedan cerca de sus hijos en la lista
    T.objects.filter(slug="recta").update(orden=0)
    T.objects.filter(slug="remalladora").update(orden=10)


def quitar(apps, schema_editor):
    apps.get_model("directorio", "TipoMaquina").objects.filter(slug__in=[t[0] for t in TIPOS], maquinaperfil__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("directorio", "0023_tipomaquina_padre")]
    operations = [migrations.RunPython(crear, quitar)]
