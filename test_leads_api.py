import os
import django
os.chdir('D:\proyectos\chambatex')
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from sitio.views import leads_data
from django.test.client import RequestFactory
f = RequestFactory()
r = f.get('/api/leads/')
print('Status:', r.status_code)
print('Content:', r.content[:500])
" 2>&1 | head -10