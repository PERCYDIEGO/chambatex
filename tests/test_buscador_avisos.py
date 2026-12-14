"""Percy 13-12-2026: «en avisos coloco busco personal y no filtra nada»."""
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from avisos.buscador import interpretar
from avisos.models import Aviso, PedidoVisto
from directorio.models import Especialidad, Perfil, Zona


class InterpretarTest(SimpleTestCase):
    def test_frases(self):
        for q, esperado in {
            "busco personal": ("personal", ""), "BUSCO PERSONAL": ("personal", ""), "personal": ("personal", ""),
            "Busco personal remalladora": ("personal", "remalladora"), "se necesita personal en Ate": ("personal", "Ate"),
            "busco chamba": ("personal", ""), "busco trabajo": ("personal", ""), "busco taller": ("taller", ""),
            "busco taller para polos": ("taller", "polos"), "ofrezco mi trabajo": ("trabajo", ""),
            "ofrezco servicio bordado": ("servicio", "bordado"), "vendo máquina recta": ("venta", "máquina recta"),
            "busco comprar recta": ("compra", "recta"), "rectista": (None, "rectista"), "personal de corte": (None, "personal de corte"),
            "": (None, ""),
            "busco un personal": ("personal", ""), "quiero chamba": ("personal", ""), "busco una chamba en Ate": ("personal", "Ate"),
            "busco costurera": ("personal", "costurera"), "necesito un rectista": ("personal", "rectista"),
            "soy rectista busco trabajo": ("personal", "rectista"), "busco remalladora": (None, "busco remalladora"),
            "compro remalladora": ("compra", "remalladora"), "vendo mi remalladora": ("venta", "remalladora"),
        }.items():
            self.assertEqual(interpretar(q), esperado, q)


class BuscadorAvisosTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        zona = lambda s, n: Zona.objects.get_or_create(slug=s, defaults={"nombre": n})[0]
        cls.gamarra, cls.ate = zona("gamarra", "Gamarra"), zona("ate", "Ate")
        rectista = Especialidad.objects.get_or_create(slug="rectista", defaults={"nombre": "Rectista"})[0]
        cls.t = Perfil.objects.create(nombre="T", slug="t-busc", tipo="taller", zona=cls.gamarra, origen="importado",
                                      ultimo_anuncio=timezone.localdate())
        cls.t.busca_personal.add(rectista)
        av = lambda **k: Aviso.objects.create(perfil=cls.t, vence=timezone.now() + timedelta(days=9), **k)
        cls.a = av(tipo="personal", titulo="Se necesita operario", detalle="Pago semanal", zona=cls.gamarra)
        cls.b = av(tipo="personal", titulo="REMALLADORA urgente", detalle="No llegar late", zona=cls.ate)
        cls.v = av(tipo="venta", categoria="maquina", titulo="Vendo Juki", detalle="MÁQUINA nueva", zona=cls.gamarra)
        for pr, z in (("polos, shorts", cls.gamarra), ("vestidos", cls.ate)):
            PedidoVisto.objects.create(ref=pr, prendas=pr, zona=z, publicado=timezone.now(), whatsapp="955000111")

    def setUp(self):
        cache.clear()

    def n(self, **p):
        return self.client.get("/avisos/", {**p, "conteo": 1}).json()["n"]

    def test_busco_personal_elige_el_tipo(self):
        r = self.client.get("/avisos/", {"q": "busco personal", "orden": "recientes"})
        self.assertEqual(parse_qs(urlsplit(r.url).query), {"tipo": ["personal"], "orden": ["recientes"], "b": ["1"]})
        h = self.client.get(r.url).content.decode()
        self.assertIn("2 avisos", h)
        self.assertIn("Son talleres que contratan", h)
        self.assertNotIn("Vendo Juki", h)

    def test_frase_y_palabra_y_no_hay_bucle(self):
        r = self.client.get("/avisos/", {"q": "Busco personal remalladora", "tipo": "venta", "marca": "Juki"}, follow=True)
        self.assertEqual(len(r.redirect_chain), 1)
        self.assertEqual(r.context["n_resultados"], 1)
        self.assertEqual(r.context["tipo"], "personal")

    def test_palabras_sueltas_zona_oficio_y_tildes(self):
        self.assertEqual(self.n(q="rectista gamarra", tipo="personal"), 1)  # oficio de la ficha + zona del aviso
        self.assertEqual(self.n(q="gamarra"), 2)
        self.assertEqual(self.n(q="maquina"), 1)
        self.assertEqual(self.n(q="máquinas"), 1)
        self.assertEqual(self.n(q="Ate"), 1)  # «late» no es Ate
        self.assertEqual(self.n(q="zzzz"), 0)

    def test_clientes_tambien_filtra(self):
        self.assertEqual(self.n(tipo="taller"), 2)
        self.assertEqual(self.n(tipo="taller", q="polo"), 1)
        self.assertEqual(self.n(tipo="taller", q="vestido ate"), 1)
        h = self.client.get("/avisos/", {"tipo": "taller", "q": "zzzz"}).content.decode()
        self.assertIn("No encontramos «zzzz» en Busco taller (clientes)", h)
        self.assertNotIn('class="pedido-portada"', h)
        self.assertNotIn("clientes buscando taller en los", h)
        h = self.client.get("/avisos/", {"tipo": "taller"}).content.decode()
        self.assertIn("2</span> clientes buscando taller en los últimos 14 días", h)
        self.assertEqual(self.n(tipo="taller", q="haga polos urgente"), 1)

    def test_tipeo_y_portada(self):
        self.assertIn("<b>busco personal</b>", self.client.get("/avisos/", {"q": "buco persnal"}).content.decode())
        self.assertEqual(self.client.get("/buscar/", {"q": "busco personal"})["Location"], "/avisos/?tipo=personal&b=1")
        self.assertNotIn("/avisos/", self.client.get("/buscar/", {"q": "busco taller"})["Location"])

    def test_plurales_en_es_y_un_solo_salto(self):
        from avisos.buscador import patron
        self.assertEqual([patron(p) for p in ("cortadores", "talleres", "confecciones", "botones", "polos")],
                         [patron(p) for p in ("cortador", "taller", "confeccion", "boton", "polo")])
        self.assertEqual(len(self.client.get("/avisos/", {"q": "vendo personal"}, follow=True).redirect_chain), 1)

    def test_sin_palabras_no_muestra_todo(self):
        for q in ("%", "😀", "(((", "de"):
            self.assertEqual(self.n(q=q), 0, q)
            self.assertEqual(self.n(q=q, tipo="taller"), 0, q)

    def test_portada_no_abre_listas_vacias(self):
        ir = lambda q: self.client.get("/buscar/", {"q": q})["Location"]
        self.assertEqual(ir("busco costurera"), "/avisos/?tipo=personal&q=costurera&b=1")
        self.assertEqual(ir("busco taller que haga polos"), "/talleres/?q=polos")
        self.assertEqual(ir("vendo mi remalladora"), "/avisos/?tipo=venta&q=remalladora&b=1")
        self.assertEqual(ir("buco persnal"), "/avisos/?q=buco+persnal")
        rosa = Perfil.objects.create(nombre="Rosa costurera", slug="rosa-c", tipo="maquinista", origen="registro")
        if Perfil.objects.registrados().filter(pk=rosa.pk).exists():
            self.assertEqual(ir("busco costurera"), "/maquinistas/?q=costurera")

    def test_caracteres_raros_no_rompen(self):
        for q in ("%", "\\", "(", "[a", "'\"", "🧵", "x" * 200, ".*", "a+b"):
            self.assertEqual(self.client.get("/avisos/", {"q": q}).status_code, 200, q)
