import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso
from django.db.models import Count

print('=== DUP ESTRICTO: mismo (enlace, perfil, tipo) ===')
qs = (Aviso.objects.exclude(enlace='')
      .exclude(perfil=None)
      .values('enlace', 'perfil_id', 'tipo').annotate(n=Count('id')).filter(n__gt=1).order_by('-n'))
print('grupos:', qs.count())
extra = 0
for r in qs[:40]:
    print(f'  {r["n"]}x enlace={r["enlace"][:55]} perfil={r["perfil_id"]} tipo={r["tipo"]}')
    extra += r['n'] - 1
print('total sobrantes (estricto):', extra)

print('\n=== DUP estricto incluyendo foto-distinta: (enlace, perfil) ===')
qs2 = (Aviso.objects.exclude(enlace='').exclude(perfil=None)
       .values('enlace', 'perfil_id').annotate(n=Count('id')).filter(n__gt=1).order_by('-n'))
print('grupos:', qs2.count())
extra2 = 0
for r in qs2[:40]:
    print(f'  {r["n"]}x enlace={r["enlace"][:55]} perfil={r["perfil_id"]}')
    extra2 += r['n'] - 1
print('total sobrantes:', extra2)