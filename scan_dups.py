import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso
from django.db.models import Count

print('=== DUPLICADOS POR ENLACE (mismo publicacion) ===')
qs = (Aviso.objects.exclude(enlace='')
      .values('enlace').annotate(n=Count('id')).filter(n__gt=1).order_by('-n'))
print('grupos con enlace repetido:', qs.count())
total_extra = 0
for r in qs[:30]:
    print(f'  {r["n"]}x  {r["enlace"][:70]}')
    total_extra += r['n'] - 1
print('avisos sobrantes por enlace (aproximado):', total_extra)

print('\n=== DUPLICADOS POR (perfil + texto) ===')
qs2 = (Aviso.objects.exclude(detalle='')
       .values('perfil_id', 'detalle').annotate(n=Count('id')).filter(n__gt=1).order_by('-n'))
print('grupos perfil+texto repetido:', qs2.count())
total_extra2 = 0
for r in qs2[:30]:
    print(f'  {r["n"]}x  perfil={r["perfil_id"]}  {r["detalle"][:60]}')
    total_extra2 += r['n'] - 1
print('avisos sobrantes por perfil+texto (aproximado):', total_extra2)