from . import servicios


def opinion(request):
    """Datos de la tarjeta «¿Cómo te va?» (solo en algunas páginas y si toca preguntar)."""
    try:
        nombre_url = request.resolver_match.url_name if request.resolver_match else ""
    except Exception:
        nombre_url = ""
    if nombre_url not in servicios.PAGINAS or not servicios.toca_preguntar(request):
        return {}
    return {"opinion_tarjeta": {"nombre": servicios.primer_nombre(request.user),
                                "pregunta": servicios.pregunta_para(request.user)}}
