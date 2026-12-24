import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from collections import defaultdict
from django.db import transaction
from avisos.models import Aviso

LOG = 'datos/duplicados_borrados_20261220.txt'

def clave(a):
    return (a.perfil_id, a.enlace.split('?')[0].rstrip('/'), (a.detalle or '')[:1200])

qs = Aviso.objects.exclude(perfil=None).exclude(enlace='')
grupos = defaultdict(list)
for a in qs:
    grupos[clave(a)].append(a)

a_borrar = []
grupos_dup = 0
for key, items in grupos.items():
    if len(items) <= 1:
        continue
    grupos_dup += 1
    # conservar: con foto, luego el ORIGINAL mas antiguo (sube el detalle sin emoji)
    items_sorted = sorted(items, key=lambda x: (not bool(x.foto), x.creado, x.id))
    keep = items_sorted[0]
    for a in items_sorted[1:]:
        a_borrar.append((a, keep))

print(f'Grupos con duplicados (perfil+enlace+detalle): {grupos_dup}')
print(f'avisos a borrar: {len(a_borrar)}')
if not a_borrar:
    print('No hay mas duplicados.')
    raise SystemExit(0)

print('\nDetalle:')
for a, keep in a_borrar:
    print(f'  BORRAR id={a.id} tipo={a.tipo}  ->  conservar id={keep.id} tipo={keep.tipo} '
          f'foto={"S" if keep.foto else "N"} creado={keep.creado}')

with transaction.atomic():
    lineas = []
    for a, keep in a_borrar:
        lineas.append(f'BORRADO id={a.id} | conserva id={keep.id} | perfil={a.perfil_id} '
                      f'enlace={a.enlace} tipo_borrado={a.tipo} | detalle={(a.detalle or "")[:60]!r}')
        a.delete()
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write('\n--- redondeo 2 (perfil+enlace+detalle) ---\n' + '\n'.join(lineas) + '\n')

print(f'\n[OK] Borrados {len(a_borrar)} mas. Log añadido: {LOG}')
print('Total avisos ahora:', Aviso.objects.count())