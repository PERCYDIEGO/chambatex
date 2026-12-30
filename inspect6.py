import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso

pares = [
    (2808, 'https://www.facebook.com/groups/651976569514642/posts/2', [7851, 7971]),
    (2547, 'https://www.facebook.com/groups/401798665366957/posts/1', [7846, 7970]),
    (10171, 'https://www.facebook.com/groups/707732830630217/posts/2', [7822, 7780]),
    (6032, 'https://www.facebook.com/groups/2938066929650168/posts/2', [7808, 7225]),
    (10689, 'https://www.facebook.com/groups/1639025463733355/posts/2', [7805, 7769]),
    (2235, 'https://www.facebook.com/groups/1470957886677991/posts/2', [7792, 7594]),
]
for perfil, enlace, ids in pares:
    print(f'\n=== perfil={perfil} ===')
    for id_ in ids:
        a = Aviso.objects.filter(pk=id_).first()
        if not a:
            print(f'  id={id_} (NO EXISTE)'); continue
        print(f'  id={a.id} tipo={a.tipo} foto={"S" if a.foto else "N"} creado={a.creado} enlace={a.enlace[:60]}')
        print(f'       detalle={(a.detalle or "")[:70]!r}')