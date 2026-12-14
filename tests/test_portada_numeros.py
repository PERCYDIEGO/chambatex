"""Percy 13-12-2026: cada número de «talleres buscan personal» en la portada es lo que se ve al tocar su enlace."""
import html
import re
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso
from directorio.models import Especialidad, Perfil, Zona


class PortadaNumerosTest(TestCase):
    def setUp(self):
        cache.clear()
        ofs = [Especialidad.objects.get_or_create(slug=s, defaults={"nombre": n})[0]
               for s, n in (("remalladora", "Remalladora"), ("rectista", "Rectista"))]
        zonas = [Zona.objects.get_or_create(slug=s, defaults={"nombre": n})[0] for s, n in (("ate", "Ate"), ("comas", "Comas"))]
        ahora = timezone.now()
        for i, dias in enumerate((0, 2, 5, 9, 12, 20)):  # el de 20 días sigue vigente: también cuenta
            p = Perfil.objects.create(nombre=f"Taller {i}", slug=f"taller-num-{i}", tipo="taller", zona=zonas[i % 2], origen="importado",
                                      ultimo_anuncio=timezone.localdate() - timedelta(days=dias))
            p.busca_personal.add(ofs[i % 2])
            a = Aviso.objects.create(perfil=p, tipo="personal", titulo="Se necesita personal", zona=zonas[i % 2], detalle="Gamarra, late",
                                     vence=ahora + timedelta(days=10))
            Aviso.objects.filter(pk=a.pk).update(creado=ahora - timedelta(days=dias))

    def test_cada_numero_es_lo_que_se_ve_al_tocarlo(self):
        h = self.client.get("/").content.decode()
        tablero = h[h.index('class="den-tablero"'):]
        self.assertIn("<b>6</b><span>avisos de talleres que buscan personal", tablero)
        enlaces = re.findall(r'<li><a href="([^"]+)">.*?<b>([\d,.]+)</b>', tablero, re.S)
        self.assertEqual(len(enlaces), 4)
        for url, n in enlaces:
            url = html.unescape(url)
            self.assertEqual(self.client.get(url + "&conteo=1").json()["n"], int(n), url)
        self.assertNotIn("fecha=", tablero)
        # el enlace viejo con 14 días también da el total
        self.assertEqual(self.client.get("/avisos/?tipo=personal&fecha=14d&conteo=1").json()["n"], 6)
