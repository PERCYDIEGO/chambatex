"""Percy 21-12-2026: «corrige para que no pase, no vayas a filtrar las máquinas que sí son de coser»."""
import io
from datetime import date

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.management.commands.importar_avisos_leads import no_es_maquina
from avisos.models import Aviso
from directorio.models import Perfil

NO_SON = [
    "Mini falda recta con abertura lateral Callao S/30 Talla 28",
    "Sandalias Planas Animal Print Leopardo – Nuevas",
    "NUEVO INGRESO OVEROL BAGGY JEANS BASTA RECTA TALLA COMPLETA",
    "Fabricación de bolsas de polietileno. Y espesores, plana, fuelle",
    "SE BUSCA CORTADORAS DE CABELLO C/S EXP - Sueldo + Comisiones",
    "Soy cortador, encimador y tizador, experiencia en telas planas y de punto",
    "Barra recta olímpica S/100 La Victoria",
    "Cartuchera recta tela hello kitty S/16",
]
SI_SON = [
    "Recta S/700 El Agustino", "Vendo recta", "Se vende una plana S/1 La Victoria", "Recta 8700 pesada S/750",
    "En venta plana 2 agujas x renovación", "Cortadora de tela S/300 La Perla", "Vendo cortadora de 8 pulgadas",
    "Recta pesada para cuero, jean, faldas y zapatillas", "Máquina de coser para sandalias y zapatillas, plana",
    "Hacía faldas y overoles, vendo recta Yuki 8700", "Soy costurera y vendo mi recta por viaje",
    "Remalladora Siruba S/1.000", "Tapetera Sakura nueva", "Cortadora Eastman 10 pulgadas",
    "Vendo máquina recta con barra de aguja nueva",
]


class NoEsMaquina(SimpleTestCase):
    def test_otras_cosas_no_son_maquinas(self):
        for t in NO_SON:
            with self.subTest(t):
                self.assertTrue(no_es_maquina(t))

    def test_las_maquinas_de_coser_se_quedan(self):
        for t in SI_SON:
            with self.subTest(t):
                self.assertFalse(no_es_maquina(t))


class ImportarSinOtrasCosas(TestCase):
    def test_la_falda_no_entra_y_la_recta_si(self):
        ahora = timezone.localtime().strftime("%Y-%m-%d %H:%M")
        Perfil.objects.create(tipo="tienda", nombre="Tienda", origen="importado", ultimo_anuncio=date.today(), enlaces=[
            {"url": "https://x.pe/1", "red": "", "fecha": ahora, "img": "", "texto": NO_SON[0]},
            {"url": "https://x.pe/2", "red": "", "fecha": ahora, "img": "", "texto": "Vendo recta Juki 8700 S/800"}])
        call_command("importar_avisos_leads", "--dias", "7", stdout=io.StringIO())
        self.assertFalse(Aviso.objects.filter(enlace="https://x.pe/1").exists())
        self.assertTrue(Aviso.objects.filter(enlace="https://x.pe/2").exists())
