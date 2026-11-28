"""Percy 27-11-2026: sección Máquinas, Vendo / Busco comprar y duplicados («si comparten precio, imagen y misma
máquina solo 1»)."""
from datetime import date

from django.test import TestCase

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.maquinas import clasificar
from directorio.models import Perfil, Zona


def tienda(nombre, textos, imgs=None, zona=None):
    imgs = imgs or [f"anuncios/{nombre[:3]}{i}.webp" for i in range(len(textos))]
    return Perfil.objects.create(tipo="tienda", nombre=nombre, origen="importado", zona=zona, ultimo_anuncio=date.today(),
                                 enlaces=[{"url": "", "red": "", "fecha": "2026-11-27 09:00", "img": im, "texto": t}
                                          for t, im in zip(textos, imgs)])


class ClasificadorTests(TestCase):
    def test_tipo_marca_estado_y_compra(self):
        c = clasificar("Vendo recta Juki automática corta hilo, usada, 1500 soles")
        self.assertEqual((c["tipos"], c["marca"], c["estado"], c["compra"]), (["recta-automatica"], "Juki", "usada", False))
        self.assertEqual(clasificar("Remalladora Pegasus mellicera")["tipos"], ["remalladora-4-hilos"])
        self.assertEqual(clasificar("Plana sun star garfio jumbo")["marca"], "Sunstar")
        self.assertTrue(clasificar("Alguien que tenga una cerradora union special en venta")["compra"])
        self.assertTrue(clasificar("Máquina fileteadora $ 800 000 Itagüí, Antioquia")["extranjero"])


class DuplicadosTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.first() or Zona.objects.create(nombre="SJL", slug="sjl")

    def test_mismo_vendedor_repite_la_maquina_con_otra_foto(self):
        p = tienda("Venta remalla", ["Vendo máquina Remalladora mellicera PEGASUS en buen estado SjL",
                                     "Vendo Remalladora mellicera PEGASUS en buen estado SjL",
                                     "Vendo recta Juki 500 soles"], zona=self.zona)
        html = self.client.get("/maquinas/").content.decode()
        self.assertEqual(html.count(f'href="{p.get_absolute_url()}#producto-'), 2)

    def test_misma_foto_en_dos_fichas_es_un_solo_anuncio(self):
        a = tienda("Vendedor A", ["Recta Juki 900 soles"], imgs=["anuncios/igual.webp"], zona=self.zona)
        b = tienda("Vendedor B", ["Recta Juki 900 soles operativa"], imgs=["anuncios/igual.webp"], zona=self.zona)
        html = self.client.get("/maquinas/").content.decode()
        self.assertEqual(html.count("#producto-"), 1)

    def test_dos_maquinas_distintas_del_mismo_vendedor_si_salen(self):
        p = tienda("Taller cierra", ["Remalladora Siruba 1200 soles", "Recta Juki 600 soles"], zona=self.zona)
        self.assertEqual(self.client.get("/maquinas/").content.decode().count(f'{p.get_absolute_url()}#producto-'), 2)


class VendoBuscoTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955000777", "Luis Vende", rol="particular", celular_verificado=True)
        self.client.force_login(self.u)

    def test_publica_su_maquina_y_sale_en_maquinas_con_filtros(self):
        from directorio.models import TipoMaquina
        tm = TipoMaquina.objects.get(slug="recta-automatica")
        r = self.client.post("/avisos/nuevo/", {"tipo": "venta", "categoria": "maquina", "tipo_maquina": tm.pk, "marca": "Juki",
                                                "estado_item": "usada", "titulo": "Recta Juki automática", "zona": self.zona.pk,
                                                "detalle": "Operativa", "precio": "1800"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:500])
        a = Aviso.objects.get(autor=self.u)
        self.assertEqual((a.tipo, a.categoria, a.marca, a.estado_item, int(a.precio)), ("venta", "maquina", "Juki", "usada", 1800))
        self.assertContains(self.client.get("/maquinas/", {"tipo": "recta"}), f"/avisos/{a.pk}/")
        self.assertContains(self.client.get("/maquinas/", {"precio": "1500-3000"}), f"/avisos/{a.pk}/")
        self.assertNotContains(self.client.get("/maquinas/", {"precio": "hasta-500"}), f"/avisos/{a.pk}/")
        d = self.client.get(f"/avisos/{a.pk}/")
        self.assertContains(d, "S/ 1,800.00")
        self.assertContains(d, "Recta automática (corta hilo) Juki · usada")

    def test_vender_maquina_exige_tipo(self):
        r = self.client.post("/avisos/nuevo/", {"tipo": "venta", "categoria": "maquina", "titulo": "Vendo máquina",
                                                "zona": self.zona.pk, "detalle": "x"})
        self.assertContains(r, "Elige el tipo de máquina")

    def test_busco_comprar_sale_en_buscan_comprar(self):
        from directorio.models import TipoMaquina
        tm = TipoMaquina.objects.get(slug="remalladora")
        self.client.post("/avisos/nuevo/", {"tipo": "compra", "categoria": "maquina", "tipo_maquina": tm.pk,
                                            "titulo": "Busco remalladora usada", "zona": self.zona.pk, "detalle": "x", "precio": "900"})
        a = Aviso.objects.get(autor=self.u)
        self.assertContains(self.client.get("/maquinas/", {"ver": "compra"}), f"/avisos/{a.pk}/")
        self.assertNotContains(self.client.get("/maquinas/"), f"/avisos/{a.pk}/")
