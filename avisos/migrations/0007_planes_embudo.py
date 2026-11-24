"""Planes según docs/PLAN_EMBUDO.md (Percy 24-11-2026): precios iguales; los pagados dan estadísticas, avisos de
30 días y destacado (20 avisos: 7 días). Solo cambia lo que sigue con el valor de fábrica: si el equipo ya lo
editó en el Admin, se respeta."""
from django.db import migrations

CAMBIOS = {
    "gratis": {
        "beneficios": ("1 aviso activo a la vez\nFicha con fotos en el directorio\nRecibir reseñas y responderlas",
                       "1 aviso activo a la vez (15 días)\nFicha con fotos en el directorio\nRecibir reseñas y responderlas\n"
                       "Ves cuántas personas vieron tu ficha"),
    },
    "20-avisos": {
        "dias_aviso": (15, 30),
        "dias_destacado": (1, 7),
        "con_estadisticas": (False, True),
        "beneficios": ("20 avisos para buscar personal, trabajo o clientes\nCada aviso dura 15 días\nTu ficha sale destacada 1 día\n"
                       "Tienes 6 meses para usarlos",
                       "20 avisos para buscar personal, trabajo o clientes\nCada aviso dura 30 días\nTu ficha sale primero 7 días\n"
                       "Estadísticas de tu ficha: visitas y mensajes por día\nTienes 6 meses para usarlos"),
    },
    "ilimitado": {
        "con_estadisticas": (False, True),
        "beneficios": ("Avisos sin límite por 30 días\nTu ficha sale destacada todo el mes\nCada aviso dura 30 días",
                       "Avisos sin límite por 30 días\nTu ficha sale primero todo el mes\nCada aviso dura 30 días\n"
                       "Estadísticas de tu ficha: visitas y mensajes por día"),
    },
}


def aplicar(apps, schema_editor, sentido=1):
    Plan = apps.get_model("avisos", "Plan")
    for codigo, campos in CAMBIOS.items():
        plan = Plan.objects.filter(codigo=codigo).first()
        if not plan:
            continue
        cambiados = []
        for campo, valores in campos.items():
            antes, despues = valores if sentido == 1 else valores[::-1]
            if getattr(plan, campo) == antes:
                setattr(plan, campo, despues)
                cambiados.append(campo)
        if cambiados:
            plan.save(update_fields=cambiados)


class Migration(migrations.Migration):
    dependencies = [("avisos", "0006_plan_con_estadisticas_suscripcion_es_prueba")]
    operations = [migrations.RunPython(aplicar, lambda a, s: aplicar(a, s, -1))]
