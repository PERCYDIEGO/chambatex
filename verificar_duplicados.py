import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

print('=== ANUNCIOS CON TEXTO EXACTO "Hola busco trabajo de ayudante en taller soy mujer" ===')
buscados = Aviso.objects.filter(titulo__icontains='busco trabajo de ayudante en taller soy mujer').order_by('-creado')
print(f'Total encontrados: {buscados.count()}')
if buscados.exists():
    for a in buscados[:20]:
        print(f'\nID: {a.id}')
        print(f'  Título: {a.titulo[:200] if a.titulo else "N/A"}')
        print(f'  Estado: {a.estado}')
        print(f'  Origen: {a.origen}')
        print(f'  Tipo: {a.tipo}')
        print(f'  Foto: {a.foto[:80] if a.foto else "Ninguna"}')
        print(f'  Origen_ref: {a.origen_ref[:80] if a.origen_ref else "Ninguno"}')
        print(f'  Creado: {a.creado}')
        print(f'  Zona: {a.zona.nombre if a.zona else "N/A"}')
        print(f'  Red: {a.origen}')
        print(f'  Perfil_id: {a.perfil_id if hasattr(a, "perfil_id") else "N/A"}')
else:
    print('No se encontraron anuncios con ese texto exacto')

print('\n\n=== BÚSQUEDA POR TEXTO EXACTO "Hola busco trabajo" ===')
buscados2 = Aviso.objects.filter(titulo__icontains='busco trabajo').order_by('-creado')
print(f'Total encontrados: {buscados2.count()}')
if buscados2.exists():
    for a in buscados2[:50]:
        print(f'\nID: {a.id}')
        print(f'  Título: {a.titulo[:150] if a.titulo else "N/A"}')
        print(f'  Origen_ref: {a.origen_ref[:50] if a.origen_ref else "Ninguno"}')
        print(f'  Creado: {a.creado}')
else:
    print('No se encontraron anuncios con ese texto')