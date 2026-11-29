"""Percy 29-11-2026: «en marketplace que traiga de 30 días». Lo de Facebook Marketplace se carga y sale en /maquinas/
hasta 30 días; el resto sigue con la regla de 7 días."""
import json
import tempfile
from datetime import date, timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from directorio import maquinas
from directorio.maquinas import items_venta
from directorio.models import Perfil

MKT = "https://www.facebook.com/marketplace/item/1814970599491871/"
GRUPO = "https://www.facebook.com/groups/123/posts/456/"


def hace(dias):
    return date.today() - timedelta(days=dias)


def fila(clave, url, dias, texto="RECTA AUTOMATICA JUKI La Victoria operativa"):
    d = hace(dias).isoformat()
    return {"tipo": "tienda", "clave": clave, "tel": "", "zona": "La Victoria", "prendas": [], "maquinas": ["Recta"],
            "servicios": [], "rubros": ["Máquinas de coser"], "busca_personal": False, "anuncios": 1, "ultimo": d,
            "redes": ["facebook"], "enlaces": [{"url": url, "red": "facebook", "fecha": f"{d} 10:00", "img": "", "texto": texto}]}


class CargaMarketplaceTests(TestCase):
    def importar(self, filas):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(filas, f)
        call_command("importar_hipertex", archivo=f.name, dias=7, stdout=StringIO())

    def test_marketplace_entra_hasta_30_dias_y_grupos_solo_7(self):
        self.importar([fila("nombre:mkt20", MKT, 20), fila("nombre:mkt40", MKT, 40),
                       fila("nombre:grupo20", GRUPO, 20), fila("nombre:grupo3", GRUPO, 3)])
        entraron = {p.ultimo_anuncio for p in Perfil.objects.all()}
        self.assertEqual(entraron, {hace(20), hace(3)})
        self.assertEqual(Perfil.objects.count(), 2)  # mkt de 20 días y grupo de 3 días


class VitrinaMarketplaceTests(TestCase):
    def setUp(self):
        maquinas._MEMO.clear()

    def tienda(self, nombre, enlaces, ultimo):
        return Perfil.objects.create(tipo="tienda", nombre=nombre, origen="importado", ultimo_anuncio=ultimo,
                                     enlaces=enlaces)

    def enlace(self, url, dias, texto):
        return {"url": url, "red": "facebook", "fecha": f"{hace(dias).isoformat()} 10:00", "img": "", "texto": texto}

    def test_marketplace_de_20_dias_sale_y_posts_viejos_de_grupo_no(self):
        self.tienda("Vendedor A", [self.enlace(MKT, 20, "Vendo recta automatica Juki operativa"),
                                   self.enlace(GRUPO, 25, "Vendo remalladora Siruba 4 hilos")], hace(20))
        self.tienda("Vendedor B", [self.enlace(MKT, 40, "Vendo recubridora Pegasus")], hace(40))
        self.tienda("Vendedor C", [self.enlace(GRUPO, 20, "Vendo botonera Brother")], hace(20))
        titulos = [i.titulo for i in items_venta("maquina")]
        self.assertEqual(len(titulos), 1, titulos)
        self.assertIn("Recta", titulos[0])

    def test_ficha_reciente_sigue_mostrando_todas_sus_publicaciones(self):
        self.tienda("Vendedor D", [self.enlace(GRUPO, 2, "Vendo botonera Brother"),
                                   self.enlace(MKT, 50, "Vendo recta Juki")], hace(2))
        self.assertEqual(len(items_venta("maquina")), 2)
