"""El deploy no puede quitar de la web lo último que se publicó."""
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from scripts import candado_deploy


class NoRetrocedeTests(SimpleTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.git("init", "-q")
        self.viejo, self.nuevo = self.commit("uno"), self.commit("dos")
        registro = self.raiz / "deploys.log"
        registro.write_text(f"2026-12-22 22:42 | claude | {self.nuevo} | https://x\n", encoding="utf-8")
        for nombre, valor in (("RAIZ", self.raiz), ("REGISTRO", registro), ("CANDADO", self.raiz / "deploy.lock")):
            p = mock.patch.object(candado_deploy, nombre, valor)
            p.start()
            self.addCleanup(p.stop)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.raiz), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, texto):
        self.git("commit", "-q", "--allow-empty", "-m", texto)
        return self.git("rev-parse", "--short", "HEAD")

    def test_con_lo_publicado_toma_el_candado(self):
        self.commit("tres")
        self.assertEqual(candado_deploy.tomar("prueba", os.getpid()), 0)

    def test_version_anterior_no_se_publica(self):
        self.git("checkout", "-q", self.viejo)
        self.assertEqual(candado_deploy.tomar("prueba", os.getpid()), 1)
        self.assertFalse(candado_deploy.CANDADO.exists())

    def test_volver_atras_solo_si_se_pide(self):
        self.git("checkout", "-q", self.viejo)
        with mock.patch.dict(os.environ, {"CHAMBATEX_VOLVER_ATRAS": "1"}):
            self.assertEqual(candado_deploy.tomar("prueba", os.getpid()), 0)
