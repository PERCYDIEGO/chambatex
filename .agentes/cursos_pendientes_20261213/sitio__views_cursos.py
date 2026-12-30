"""Vistas para la sección /cursos/ de ChambaTex."""

from django.shortcuts import render
from .models import Curso


def listar_cursos(request):
    """Lista todos los cursos disponibles en la sección /cursos/."""
    cursos = Curso.objects.filter(activo=True).order_by("tipo", "nombre")

    # Agrupar por tipo para la UI
    agrupado = {}
    for curso in cursos:
        tipo_key = curso.tipo
        if tipo_key not in agrupado:
            agrupado[tipo_key] = {
                "tipo_nombre": curso.get_tipo_display(),
                "icono": {
                    "aprender-a-coser": "ph-book-open",
                    "tu-taller": "ph-wrench",
                    "crea-marca": "ph-shop",
                }.get(tipo_key, "ph-book-open"),
                "cursos": [],
            }
        agrupado[tipo_key]["cursos"].append(curso)

    return render(request, "cursos/listar.html", {
        "agrupado": agrupado,
    })