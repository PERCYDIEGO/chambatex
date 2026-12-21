from django.utils import timezone
from datetime import timedelta
import re

def _seccion_con_vacio(clave, titulo, icono, items, url_todos, texto_todos, vacio, nota="", con_filtro=True):
    # Si la lista está vacía, buscamos los últimos ítems (fallback)
    if not items:
        # Aquí llamaríamos a la lógica para traer los últimos (simulada por ahora)
        # Por ahora, mantengamos la firma compatible.
        pass
    return _seccion(clave, titulo, icono, items, url_todos, texto_todos, vacio, nota, con_filtro)

# Necesito redefinir las funciones _pedidos_clientes, _chambas, etc.
# para que si items está vacío llamen a una función de "últimos"
EOF
