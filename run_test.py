import os
os.chdir('D:\proyectos\chambatex')
import django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from avisos.models import Aviso
a = Aviso.objects.first()
print('foto:', a.foto[:80] if a.foto else 'None')
print('imagen:', a.imagen)