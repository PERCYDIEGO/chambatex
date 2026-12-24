import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from django.db import transaction
from avisos.models import Aviso
from avisos.management.commands import importar_avisos_leads as m

print('=== TEST DEDUP (en transaccion, se revierte) ===')
try:
    with transaction.atomic():
        # 1) crear un aviso "existente" con texto conocido y ref viejo (bug) y otro con ref nuevo
        txt = 'Lead de prueba duplicado 2026-12-20'
        ref_nuevo = m._ref_lead(txt, 'https://fb.com/a', '')
        base = {"autor": None, "tipo": Aviso.Tipo.TRABAJO, "origen": Aviso.Origen.IMPORTADO,
                "perfil": None, "titulo": txt[:90], "detalle": txt[:1200],
                "creado": __import__('django.utils', fromlist=['timezone']).timezone.now(),
                "enlace": '', "foto": ''}
        a1 = Aviso.objects.create(origen_ref='hxl:OLDREF000000000000000000000000000000000', **base)
        print('Creado aviso de prueba id=', a1.id)

        # 2) re-sincronizar el MISMO texto con enlace distinto -> debe encontrar a1 (no crear copia)
        encontrado, ref = m._aviso_existente(txt, 'https://fb.com/OTRA-VAR', '', None, None, None)
        print('Re-sync con enlace distinto encuentra:', encontrado.id if encontrado else None, '(debe ser', a1.id, ')')

        # 3) texto nuevo -> None (debe crear)
        nuevo = 'Lead nuevo prueba 2026-12-20 que no existe'
        f, ref2 = m._aviso_existente(nuevo, '', '', None, None, None)
        print('Texto nuevo devuelve:', f.id if f else None, '(debe ser None)')

        assert encontrado is not None and encontrado.id == a1.id, 'FALLO: no encontró el duplicado por texto'
        assert f is None, 'FALLO: creó copia de texto nuevo'
        print('\n✅ DEDUP CORRECTO: no crea copia del mismo texto aunque cambie el enlace.')
finally:
    print('Transaccion revertida (sin cambios en BD)')