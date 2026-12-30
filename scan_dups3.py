import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from collections import defaultdict
from avisos.models import Aviso

print('=== DUP por (perfil, foto) cuando hay foto ===')
g = defaultdict(list)
for a in Aviso.objects.exclude(foto='').exclude(perfil=None).values_list('id', 'perfil_id', 'foto', 'tipo'):
    g[(a[1], a[2])].append(a)
dups = {k: v for k, v in g.items() if len(v) > 1}
print('grupos:', len(dups), 'sobrantes:', sum(len(v) - 1 for v in dups.values()))
for k, v in list(dups.items())[:15]:
    print(f'  perfil={k[0]} foto={k[1][:40]}... n={len(v)} ids={[x[0] for x in v]}')

print('\n=== DUP por (perfil, enlace) cuando enlace y NO hay foto (texto) ===')
g2 = defaultdict(list)
for a in Aviso.objects.exclude(enlace='').exclude(perfil=None).exclude(foto='').values_list('id', 'perfil_id', 'enlace', 'tipo'):
    g2[(a[1], a[2].split('?')[0].rstrip('/'))].append(a)
dups2 = {k: v for k, v in g2.items() if len(v) > 1}
print('grupos:', len(dups2), 'sobrantes:', sum(len(v) - 1 for v in dups2.values()))
for k, v in list(dups2.items())[:15]:
    print(f'  perfil={k[0]} n={len(v)} ids={[x[0] for x in v]}')