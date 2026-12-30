import os, sys
os.chdir('D:\proyectos\chambatex')
import django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso
from directorio.models import Perfil
print('Total Avisos:', Aviso.objects.count())
print('Avisos Importados:', Aviso.objects.filter(origen=Aviso.Origen.IMPORTADO).count())
print('Avisos Propios:', Aviso.objects.filter(origen=Aviso.Origen.REGISTRO).count())