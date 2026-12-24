import os
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
import django
django.setup()
from avisos.models import Aviso
# Check if any avisos have foto
count = Aviso.objects.filter(foto__isnull=False).exclude(foto='').count()
total = Aviso.objects.count()
print(f'Total avisos: {total}')
print(f'Avisos con foto: {count}')
# Show an example
if Aviso.objects.exists():
    a = Aviso.objects.first()
    print(f'Foto del ejemplo: {a.foto[:50] if a.foto else ""} / {a.imagen}')