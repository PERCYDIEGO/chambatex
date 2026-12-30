import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from collections import defaultdict
from avisos.models import Aviso

def check(label, keyfn):
    g = defaultdict(list)
    for a in Aviso.objects.exclude(perfil=None).values_list('id', 'perfil_id'):
        pass
    # re-leer con campos
    pass

# (perfil, enlace) cualquier foto
g = defaultdict(list)
for id_, p, e in Aviso.objects.exclude(enlace='').exclude(perfil=None).values_list('id', 'perfil_id', 'enlace'):
    g[(p, e.split('?')[0].rstrip('/'))].append(id_)
d1 = {k: v for k, v in g.items() if len(v) > 1}
print(f'(perfil,enlace) con foto: grupos={len(d1)} sobrantes={sum(len(v)-1 for v in d1.values())}')
for k, v in list(d1.items())[:10]:
    print('  ', k[0], k[1][:50], v)

# (perfil, foto)
g2 = defaultdict(list)
for id_, p, f in Aviso.objects.exclude(foto='').exclude(perfil=None).values_list('id', 'perfil_id', 'foto'):
    g2[(p, f)].append(id_)
d2 = {k: v for k, v in g2.items() if len(v) > 1}
print(f'(perfil,foto): grupos={len(d2)} sobrantes={sum(len(v)-1 for v in d2.values())}')
for k, v in list(d2.items())[:10]:
    print('  ', k[0], k[1][:40], v)

# (perfil, enlace, tipo) - duplicados ya sin enlace distinto?
g3 = defaultdict(list)
for id_, p, e, t in Aviso.objects.exclude(enlace='').exclude(perfil=None).values_list('id', 'perfil_id', 'enlace', 'tipo'):
    g3[(p, e.split('?')[0].rstrip('/'), t)].append(id_)
d3 = {k: v for k, v in g3.items() if len(v) > 1}
print(f'(perfil,enlace,tipo): grupos={len(d3)} sobrantes={sum(len(v)-1 for v in d3.values())}')
for k, v in list(d3.items())[:10]:
    print('  ', k[0], k[2], k[1][:50], v)

print('\nTotal avisos:', Aviso.objects.count())
print('Avisos sin perfil (leads sueltos del buzon):', Aviso.objects.filter(perfil=None).count())