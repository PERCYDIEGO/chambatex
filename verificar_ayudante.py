import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

print('=== BUSCANDO "busco trabajo de ayudante" ===')
buscados = Aviso.objects.filter(texto__icontains='busco trabajo').order_by('-creado')
print(f'Total encontrados: {buscados.count()}')
if busquedos.exists():
    for a in busquedos[:20]:
        print(f'\nID: {a.id}')
        print(f'  Texto: {a.titulo[:200] if a.titulo else "N/A"}')
        print(f'  Estado: {a.estado}')
        print(f'  Origen: {a.origen}')
        print(f'  Tipo: {a.tipo}')
        print(f'  Contacto: {a.contacto}')
        print(f'  Foto: {a.foto[:80] if a.foto else "Ninguna"}')
        print(f'  Origen_ref: {a.origen_ref[:60] if a.origen_ref else "Ninguno"}')
        print(f'  Creado: {a.creado}')
        print(f'  Zona: {a.zona.nombre if a.zona else "N/A"}')
        print(f'  Red: {a.origen}')
else:
    print('No se encontraron anuncios con "busco trabajo"')