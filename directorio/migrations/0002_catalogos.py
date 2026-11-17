"""Catálogos de arranque. Después se amplían desde el panel (no hace falta otra migración)."""
from django.db import migrations
from django.utils.text import slugify

ZONAS = ["Gamarra", "La Victoria", "San Juan de Lurigancho", "Ate", "Santa Anita", "El Agustino", "San Martín de Porres",
         "Los Olivos", "Comas", "Puente Piedra", "Carabayllo", "Independencia", "Villa El Salvador", "Villa María del Triunfo",
         "San Juan de Miraflores", "Chorrillos", "Surquillo", "Breña", "Cercado de Lima", "Rímac", "San Luis", "Callao",
         "Chaclacayo", "Lurigancho-Chosica", "Fuera de Lima"]
PRENDAS = [("Polos", "polo,t-shirt"), ("Jeans", "jean,denim,drill"), ("Pantalones", "pantalon"), ("Bebé y niños", "bebe,niño,infantil"),
           ("Casacas", "casaca,chaqueta"), ("Vestidos", "vestido"), ("Poleras y hoodies", "polera,hoodie,capucha"), ("Shorts", "short,bermuda"),
           ("Ropa deportiva", "deportiva,buzo deportivo,leggings,licra"), ("Blusas", "blusa"), ("Camisas", "camisa"), ("Lencería", "lenceria,ropa interior"),
           ("Buzos", "buzo"), ("Uniformes", "uniforme,escolar,corporativo"), ("Chompas y tejido", "chompa,tejido punto"), ("Gorras y accesorios", "gorra")]
ESPECIALIDADES = [("Rectista", "recta,costurera"), ("Remalladora", "remalle,remallador,overlock"), ("Recubierto", "recubridora,recubiertista"),
                  ("Tapetera / collareta", "tapete,collaretera"), ("Cortador", "corte,cortadora"), ("Todista", "todo,maquinista completo"),
                  ("Ayudante de costura", "ayudante,habilitado"), ("Planchador", "plancha,planchado"), ("Bordador", "bordado"),
                  ("Encargado de taller", "supervisor,jefe de taller"), ("Control de calidad", "calidad,revisado")]
SERVICIOS = [("Confección completa (maquila)", "ph-factory", "maquila,confeccion"), ("Corte", "ph-scissors", "cortado"),
             ("Bordado", "ph-flower", "bordados"), ("Estampado", "ph-paint-brush", "serigrafia,sublimado,dtf,vinil"),
             ("Ojal y botón", "ph-circles-four", "ojal,boton,botones"), ("Patronaje y moldes", "ph-ruler", "patron,patronera,molde,escalado"),
             ("Remalle y recubierto", "ph-needle", "remalle,recubierto"), ("Tapete y collareta", "ph-needle", "tapete"),
             ("Atraque", "ph-push-pin", "atracadora"), ("Planchado y acabado", "ph-t-shirt", "plancha,fusionado,acabados,empaque"),
             ("Lavandería y teñido", "ph-drop", "lavado,tenido,lavanderia"), ("Técnico de máquinas", "ph-wrench", "mecanico,reparacion,mantenimiento"),
             ("Venta de máquinas", "ph-gear", "maquinas,juki,siruba"), ("Hilos e insumos", "ph-spiral", "avios,hilos,cierres"),
             ("Etiquetas", "ph-tag", "etiqueta,marquilla"), ("Telas", "ph-stack", "tela,jersey,french terry,drill"),
             ("Diseño y ficha técnica", "ph-pencil-ruler", "diseño,ficha tecnica,muestras")]
MAQUINAS = ["Recta", "Remalladora", "Recubridora", "Tapetera", "Collaretera", "Atracadora", "Ojaladora", "Botonera",
            "Cortadora vertical", "Cortadora circular", "Bordadora", "Pretinadora", "Plancha industrial", "Estampadora"]


def cargar(apps, schema_editor):
    Zona, Prenda, Especialidad, Servicio, TipoMaquina = (apps.get_model("directorio", m) for m in
                                                         ["Zona", "Prenda", "Especialidad", "Servicio", "TipoMaquina"])
    for i, n in enumerate(ZONAS):
        Zona.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i})
    for i, (n, s) in enumerate(PRENDAS):
        Prenda.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i, "sinonimos": s})
    for i, (n, s) in enumerate(ESPECIALIDADES):
        Especialidad.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i, "sinonimos": s})
    for i, (n, ic, s) in enumerate(SERVICIOS):
        Servicio.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i, "icono": ic, "sinonimos": s})
    for i, n in enumerate(MAQUINAS):
        TipoMaquina.objects.get_or_create(slug=slugify(n), defaults={"nombre": n, "orden": i})


class Migration(migrations.Migration):
    dependencies = [("directorio", "0001_initial")]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
