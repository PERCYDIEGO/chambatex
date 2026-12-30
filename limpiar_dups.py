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
    return (a.enlace.split('?')[0].rstrip('/'), a.perfil_id, a.tipo)

qs = (Aviso.objects.exclude(enlace='').exclude(perfil=None)
      .select_related('perfil'))
grupos = defaultdict(list)
for a in qs:
    grupos[clave(a)].append(a)

a_borrar = []
for key, items in grupos.items():
    if len(items) <= 1:
        continue
    # conservar el mejor: con foto, luego mas antiguo
    items_sorted = sorted(items, key=lambda x: (not bool(x.foto), x.creado, x.id))
    keep = items_sorted[0]
    for a in items_sorted[1:]:
        a_borrar.append((a, keep))

print(f'Grupos con duplicados: {sum(1 for v in grupos.values() if len(v) > 1)}')
print(f'Verificar: avisos a borrar = {len(a_borrar)}')

if not a_borrar:
    print('No hay duplicados estrictos.')
    raise SystemExit(0)

with transaction.atomic():
    lineas = []
    for a, keep in a_borrar:
        lineas.append(f'BORRADO id={a.id} | conserva id={keep.id} | enlace={a.enlace} '
                      f'perfil={a.perfil_id} tipo={a.tipo} creado={a.creado} | detalle={(a.detalle or "")[:60]!r}')
        a.delete()
    with open(LOG, 'w', encoding='utf-8') as f:
        f.write(f'Fecha: 2026-12-20\nTotal borrados: {len(lineas)}\n\n' + '\n'.join(lineas))

print(f'\n[OK] Borrados {len(a_borrar)} duplicados. Log: {LOG}')

# verificacion
restantes = 0
for key, items in grupos.items():
    if len(items) > 1:
        actual = Aviso.objects.filter(enlace__iexact=key[0], perfil_id=key[1], tipo=key[2]).count()
        if actual > 1:
            restantes += actual
print('Duplicados estrictos restantes en BD:', sum(
    Aviso.objects.filter(enlace__iexact=k[0], perfil_id=k[1], tipo=k[2]).count()
    for k in grupos if len(grupos[k]) > 1))
print('Total avisos ahora:', Aviso.objects.count())