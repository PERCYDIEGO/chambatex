import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from collections import defaultdict
from avisos.models import Aviso

print('=== LIMPIEZA DE DUPLICADOS ESTRICTOS (enlace + perfil + tipo) ===')
# agrupar por (enlace normalizado, perfil, tipo)
grupos = defaultdict(list)
qs = (Aviso.objects.exclude(enlace='').exclude(perfil=None)
      .values_list('id', 'enlace', 'perfil_id', 'tipo', 'foto', 'creado'))
for id_, enlace, perfil, tipo, foto, creado in qs:
    # normalizar enlace: quitar query y barra final
    key = (enlace.split('?')[0].rstrip('/'), perfil, tipo)
    grupos[key].append((id_, bool(foto), creado, id_))

borrados = []
conservados = 0
for key, items in grupos.items():
    if len(items) <= 1:
        continue
    # ordenar: primero los que tienen foto (mas datos), luego el mas antiguo (menor id)
    items_sorted = sorted(items, key=lambda x: (not x[1], x[2]))
    keep = items_sorted[0][3]
    conservados += 1
    for id_, *_ in items_sorted[1:]:
        borrados.append((id_, keep, key))

print(f'grupos con duplicados: {sum(1 for v in grupos.values() if len(v) > 1)}')
print(f'avisos a borrar: {len(borrados)}')
print('\nDetalle (borra -> conserva):')
for id_, keep, key in borrados[:60]:
    print(f'  id={id_}  ->  se conserva id={keep}  enlace={key[0][:50]} perfil={key[1]} tipo={key[2]}')

if not borrados:
    print('\nNo hay duplicados estrictos. Nada que borrar.')
else:
    print('\n⚠️  NO se borra aún: revisa la lista y confirma.')
    print('IDs a borrar:', [b[0] for b in borrados])