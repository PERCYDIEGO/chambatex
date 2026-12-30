import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

url = 'https://www.facebook.com/groups/830782924554454/posts/1978492579783477'
print('=== Detalle de enlace con 3 avisos ===')
for a in Aviso.objects.filter(enlace=url).order_by('id'):
    print(f'  id={a.id} perfil={a.perfil_id if a.perfil else None} tipo={a.tipo} foto={"S" if a.foto else "N"} '
          f'creado={a.creado} detalle={(a.detalle or "")[:50]!r} ref={a.origen_ref[:25]}')

print('\n=== Otro 3x ===')
url2 = 'https://www.facebook.com/groups/651976569514642/posts/2005006577544961'
for a in Aviso.objects.filter(enlace=url2).order_by('id'):
    print(f'  id={a.id} perfil={a.perfil_id if a.perfil else None} tipo={a.tipo} foto={"S" if a.foto else "N"} '
          f'creado={a.creado} ref={a.origen_ref[:25]}')