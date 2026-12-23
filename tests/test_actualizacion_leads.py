"""13-12-2026: la actualización de leads se cayó (dirección solo IPv6, scripts sin BOM, 36-47 min por consultas aviso
por aviso, candado sin soltar). Estas pruebas fallan si alguien repite alguno de esos cambios."""
import io
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from avisos.models import Aviso
from directorio.management.commands import importar_hipertex
from directorio.management.commands.importar_hipertex import ref_privada
from directorio.models import Perfil, Tipo, Zona
from sitio.models import Actualizacion

SCRIPTS = Path(settings.BASE_DIR) / "scripts"


def exportador_sin_central():
    """Carga el exportador con la fuente aislada; no abre servicios reales."""
    spec = importlib.util.spec_from_file_location("exportador_prueba", SCRIPTS / "exportar_hipertex.py")
    modulo = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", list(sys.path)), patch.dict(sys.modules, {"directorio": object()}):
        spec.loader.exec_module(modulo)
    return modulo


class ExportacionTextoTests(SimpleTestCase):
    def test_whatsapp_solo_texto_sin_exponer_invitacion_y_sin_repetir(self):
        exportador = exportador_sin_central()
        aviso = {"red": "whatsapp", "url": "https://chat.whatsapp.com/invite/NO_PUBLICAR",
                 "texto": "Ofrezco servicio de bordado en Lima", "fecha": "2026-12-19 12:00"}
        with patch.object(exportador, "_img", return_value=""):
            salida = exportador._enlaces({"avisos": [aviso, aviso]})
        self.assertEqual(len(salida), 1)
        self.assertEqual(salida[0]["texto"], aviso["texto"])
        self.assertEqual((salida[0]["url"], salida[0]["img"]), ("", ""))

    def test_mismo_afiche_republicado_sale_una_vez_y_otra_maquina_no_se_junta(self):
        exportador = exportador_sin_central()
        afiche = "[Texto de la imagen] Vendo ({}, Bayobar): 01 Recta Juki 8300 mecánica (Servo) escribir al 900000000 {}"
        remalle = "Vendo máquina remalladora industrial Consew en San Juan de Lurigancho S/{}"
        textos = [afiche.format("SJL", ""), afiche.format("SJL", "259"), afiche.format("SJL", "215 p.m."),
                  afiche.format("SJLt", "10:02"), remalle.format(200), remalle.format(150),
                  remalle.format(150).replace("Consew", "Siruba"), "Recta Juki", "Recta Juki"]
        avisos = [{"red": "whatsapp", "id": str(i), "texto": t, "fecha": f"2026-12-{20 - i} 12:00"}
                  for i, t in enumerate(textos)]
        with patch.object(exportador.exportar_leads, "_img", side_effect=lambda a: f"{a['id']}.jpg"):
            salida = exportador._enlaces({"avisos": avisos}, 10)
        self.assertEqual([e["img"] for e in salida], [f"{i}.jpg" for i in (0, 4, 5, 6, 7, 8)])

    def test_no_inventa_aviso_sin_texto_foto_ni_enlace(self):
        exportador = exportador_sin_central()
        with patch.object(exportador, "_img", return_value=""):
            self.assertEqual(exportador._enlaces({"avisos": [{"red": "whatsapp"}]}), [])


class ScriptsTests(SimpleTestCase):
    def test_ps1_con_tildes_llevan_bom(self):
        """Windows PowerShell 5.1 lee sin BOM como ANSI: tildes rotas y hasta errores de sintaxis."""
        malos = [p.name for p in SCRIPTS.glob("*.ps1")
                 if any(b > 127 for b in p.read_bytes()) and not p.read_bytes().startswith(b"\xef\xbb\xbf")]
        self.assertEqual(malos, [])

    @skipUnless(os.name == "nt", "solo Windows")
    def test_ps1_se_pueden_ejecutar_en_powershell_5(self):
        orden = ("Get-ChildItem '%s\\*.ps1' | ForEach-Object { $e=$null; [void][Management.Automation.Language.Parser]"
                 "::ParseFile($_.FullName,[ref]$null,[ref]$e); if ($e) { $_.Name } }" % SCRIPTS)
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", orden], capture_output=True, text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))

    def test_la_carga_no_depende_de_la_direccion_solo_ipv6(self):
        for nombre in ("sincronizar_hipertex.ps1", "vigilar_actualizacion.ps1"):
            t = (SCRIPTS / nombre).read_text(encoding="utf-8-sig")
            self.assertFalse("postgresql://" in t, f"{nombre}: usa Url-Nube de conexion_nube.ps1")
            self.assertTrue("conexion_nube.ps1" in t, nombre)
        t = (SCRIPTS / "conexion_nube.ps1").read_text(encoding="utf-8-sig")
        self.assertLess(t.index("if (Responde $cfg.PROD_POOLER)"), t.index("if (Responde $directo)"))  # el pooler (IPv4) va primero


class FichasAlDiaTests(SimpleTestCase):
    def _clave(self, host, user, opciones=""):
        s = {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": 5432, "NAME": "postgres", "USER": user,
             "OPTIONS": {"options": opciones}}
        with patch.object(connection, "settings_dict", s):
            return importar_hipertex._destino_bd()

    def test_misma_base_por_pooler_o_directo(self):
        pooler = self._clave("aws-1-x.pooler.supabase.com", "postgres.abc")
        self.assertEqual(pooler, self._clave("db.abc.supabase.co", "postgres", "-c statement_timeout=0"))
        self.assertNotEqual(pooler, self._clave("aws-1-x.pooler.supabase.com", "postgres.abc", "-c search_path=dev"))
        self.assertNotEqual(pooler, self._clave("aws-1-x.pooler.supabase.com", "postgres.otra"))


class ImportadoresRapidosTests(TestCase):
    """Repetir la carga sin cambios no puede costar consultas por cada aviso (en la nube son ~0.1 s cada una)."""

    def _consultas(self, orden, *args, **kw):
        with CaptureQueriesContext(connection) as c:
            call_command(orden, *args, stdout=io.StringIO(), **kw)
        return len(c)

    def _personal(self, n):
        hoy = timezone.localtime().strftime("%Y-%m-%d %H:%M")
        filas = []
        for i in range(n):
            Perfil.objects.get_or_create(origen_ref=ref_privada(f"hipertex:taller:r{i}"), defaults={
                "tipo": Tipo.TALLER, "nombre": f"T{i}", "origen": "importado", "zona": Zona.objects.first()})
            filas.append({"tipo": "taller", "clave": f"r{i}", "tel": "", "da_servicio": False, "personal": [
                {"url": f"https://www.facebook.com/groups/1/posts/{i}/", "fecha": hoy, "img": "",
                 "texto": f"Se necesita remallador para polos turno {i}"}]})
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(filas, f)
        f.close()
        self.addCleanup(os.unlink, f.name)
        call_command("importar_avisos_personal", archivo=f.name, stdout=io.StringIO())
        self.assertEqual(Aviso.objects.filter(tipo="personal").count(), n)
        return f.name

    def test_personal_sin_cambios(self):
        pocos = self._consultas("importar_avisos_personal", archivo=self._personal(3))
        muchos = self._consultas("importar_avisos_personal", archivo=self._personal(15))
        self.assertEqual(pocos, muchos)

    def test_personal_si_cambia_se_actualiza_y_respeta_moderacion(self):
        archivo = self._personal(2)
        Aviso.objects.filter(tipo="personal").update(detalle="viejo", estado="oculto")
        call_command("importar_avisos_personal", archivo=archivo, stdout=io.StringIO())
        self.assertFalse(Aviso.objects.filter(detalle="viejo").exists())
        self.assertEqual(Aviso.objects.filter(estado="oculto").count(), 2)

    def _leads(self, desde, hasta):
        hace = timezone.localtime() - timedelta(days=1)
        for i in range(desde, hasta):
            Perfil.objects.create(tipo=Tipo.MAQUINISTA, nombre=f"M{i}", zona=Zona.objects.first(), origen="importado",
                                  ultimo_anuncio=hace.date(), enlaces=[{
                                      "url": f"https://www.facebook.com/groups/1/posts/9{i}/", "img": "",
                                      "fecha": hace.strftime("%Y-%m-%d %H:%M"), "texto": f"Busco trabajo de rectista turno {i}"}])
        call_command("importar_avisos_leads", "--dias", "7", stdout=io.StringIO())
        self.assertEqual(Aviso.objects.filter(tipo="trabajo").count(), hasta)

    def test_leads_sin_cambios(self):
        self._leads(0, 3)
        pocos = self._consultas("importar_avisos_leads", "--dias", "7")
        self._leads(3, 15)
        self.assertEqual(pocos, self._consultas("importar_avisos_leads", "--dias", "7"))

    def test_leads_si_cambia_se_actualiza(self):
        self._leads(0, 2)
        Aviso.objects.filter(tipo="trabajo").update(titulo="viejo", zona=None)
        call_command("importar_avisos_leads", "--dias", "7", stdout=io.StringIO())
        self.assertFalse(Aviso.objects.filter(titulo="viejo").exists())
        self.assertFalse(Aviso.objects.filter(tipo="trabajo", zona=None).exists())

    def test_servicio_de_texto_llega_a_avisos_anonimizado_y_no_se_duplica(self):
        exportador = exportador_sin_central()
        ahora = timezone.localtime()
        texto = "Ofrezco servicio de bordado en Lima. WhatsApp 999111222"
        with patch.object(exportador, "_img", return_value=""):
            enlaces = exportador._enlaces({"avisos": [{"red": "whatsapp", "texto": texto,
                        "url": "https://chat.whatsapp.com/invite/NO_PUBLICAR",
                        "fecha": ahora.strftime("%Y-%m-%d %H:%M")}]})
        # Recorre la misma anonimización previa que importar_hipertex aplica a la ficha.
        enlaces_publicos = importar_hipertex.enlaces_validos(enlaces)
        perfil = Perfil.objects.create(tipo=Tipo.PROVEEDOR, nombre="Servicio de prueba", origen="importado",
                                       ultimo_anuncio=ahora.date(), enlaces=enlaces_publicos)
        for _ in range(2):
            call_command("importar_avisos_leads", "--dias", "7", stdout=io.StringIO())
        aviso = Aviso.objects.get(perfil=perfil)
        self.assertEqual(aviso.tipo, Aviso.Tipo.SERVICIO)
        self.assertEqual(aviso.enlace, "")
        self.assertNotIn("999111222", aviso.detalle)
        self.assertNotIn("chat.whatsapp.com", aviso.detalle)


class OmitidaTests(TestCase):
    def test_omitida_no_es_una_carga_correcta(self):
        for linea in ("OMITIDA | ya hay otra sincronizacion corriendo", "OMITIDA | ya hay otra sincronización corriendo"):
            act = Actualizacion.objects.create(estado="corriendo")
            f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
            f.write(f"2026-12-12 18:05 {linea}\n")
            f.close()
            self.addCleanup(os.unlink, f.name)
            call_command("actualizacion", "terminar", "--id", str(act.pk), "--archivo", f.name, stdout=io.StringIO())
            act.refresh_from_db()
            self.assertEqual(act.estado, "error")
            self.assertIn("ya había otra", act.resumen)
