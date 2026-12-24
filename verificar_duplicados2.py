import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

print('=== DUPLICADOS A ELIMINAR ===')
buscados = Aviso.objects.filter(titulo__icontains='busco trabajo de ayudante en taller soy mujer').order_by('creado')
print(f'Total: {buscados.count()}')
for a in buscados:
    print(f'  ID {a.id}: creado={a.creado}, enlace={"Sí" if a.enlace else "No"}, ref={a.origen_ref[:40] if a.origen_ref else "Ninguno"}')