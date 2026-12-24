import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

print('=== BUSCANDO "busco trabajo de ayudante" ===')
buscados = Aviso.objects.filter(detalle__icontains='busco trabajo').order_by('-creado')
print(f'Total encontrados: {buscados.count()}')
if buscados.exists():
    for a in buscados[:10]:
        print(f'\nID: {a.id}')
        print(f'  Título: {a.titulo[:200] if a.titulo else "N/A"}')
        print(f'  Estado: {a.estado}')
        print(f'  Origen: {a.origen}')
        print(f'  Tipo: {a.tipo}')
        print(f'  Foto: {a.foto[:80] if a.foto else "Ninguna"}')
        print(f'  Origen_ref: {a.origen_ref[:60] if a.origen_ref else "Ninguno"}')
        print(f'  Creado: {a.creado}')
        print(f'  Zona: {a.zona.nombre if a.zona else "N/A"}')
        print(f'  Red: {a.origen}')
else:
    print('No se encontraron anuncios con "busco trabajo"')