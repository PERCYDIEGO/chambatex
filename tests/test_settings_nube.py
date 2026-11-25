"""La configuración debe cargar igual que en Vercel (con Supabase). En local no se ejecuta esa rama."""
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


class SettingsNubeTests(SimpleTestCase):
    def test_settings_carga_con_supabase(self):
        env = dict(os.environ, SECRET_KEY="x" * 50, DEBUG="false", SUPABASE_URL="https://x.supabase.co",
                   SUPABASE_SERVICE_KEY="srv", SUPABASE_ANON_KEY="anon", DATABASE_URL="postgres://u:p@localhost:5432/db",
                   DJANGO_SETTINGS_MODULE="config.settings")
        r = subprocess.run([sys.executable, "-c", "import django; from django.conf import settings; settings.STORAGES; print('ok')"],
                           cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("ok", r.stdout)
