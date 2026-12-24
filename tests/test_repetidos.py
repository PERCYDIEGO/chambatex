"""Una publicación = un aviso, y ningún importado con el contacto a la vista (Percy 24-12-2026)."""
import json
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from avisos.models import Aviso
from avisos.repetidos import mismo_anuncio
from directorio.management.commands.importar_hipertex import ref_privada
from directorio.models import Perfil, Tipo, Zona
from sitio.buzon_consumidor import sincronizar

TEXTO = "Ofrezco servicio de bordado para polos en Lima, entregas puntuales y buen acabado."
URL = "https://www.facebook.com/groups/1/posts/{}/"


class TapadoTests(TestCase):
    CRUDO = "Vendo recta 987654321 correo ana@gmail.com ver https://wa.me/51987654321"

    def test_importado_se_tapa_venga_de_donde_venga(self):
        a = Aviso.objects.create(origen="importado", tipo="venta", titulo=self.CRUDO[:90], detalle=self.CRUDO)
        a.refresh_from_db()
        for campo in (a.titulo, a.detalle):
            for dato in ("987654321", "gmail", "wa.me"):
                self.assertNotIn(dato, campo)
        self.assertIn("Vendo recta", a.detalle)

    def test_el_del_usuario_no_se_toca(self):
        a = Aviso.objects.create(tipo="venta", titulo="Recta", detalle=self.CRUDO)
        a.refresh_from_db()
        self.assertEqual(a.detalle, self.CRUDO)


class MismoAnuncioTests(TestCase):
    def test_compara(self):
        self.assertTrue(mismo_anuncio(TEXTO, TEXTO.upper() + " WhatsApp (oculto) Ver más"))
        self.assertFalse(mismo_anuncio(TEXTO, "Vendo remalladora Juki de segunda en Gamarra, precio a tratar."))
        self.assertFalse(mismo_anuncio("", TEXTO))


class CargaSinCopiasTests(TestCase):
    def ficha(self, *entradas, **extra):
        return Perfil.objects.create(**{"tipo": Tipo.PROVEEDOR, "nombre": "B", "zona": Zona.objects.first(),
                                        "origen": "importado", "ultimo_anuncio": timezone.localdate(),
                                        "enlaces": list(entradas), **extra})

    def entrada(self, n, texto=TEXTO, dias=1):
        cuando = timezone.localtime() - timedelta(days=dias)
        return {"url": URL.format(n), "texto": texto, "img": "", "fecha": cuando.strftime("%Y-%m-%d"),
                "iso": cuando.strftime("%Y-%m-%d %H:%M")}

    def leads(self):
        call_command("importar_avisos_leads", dias=30, stdout=StringIO())

    def buzon(self, n, dias=0, id_="1", **extra):
        ruta = Path(tempfile.mkdtemp()) / "b.jsonl"
        ruta.write_text(json.dumps({"id": id_, "nicho": "n", "tipo": "servicio", "url": URL.format(n), "texto": TEXTO,
                                    "encontrado_en": "publicacion",
                                    "capturado": (timezone.now() - timedelta(days=dias)).isoformat(), **extra}) + "\n",
                        encoding="utf-8")
        return sincronizar({"id": "d", "nichos": ["n"], "tipos": {
            "servicio": {"clase": "aviso", "ficha": "proveedor", "aviso": "servicio", "dias": 14}}}, ruta)

    def test_mismo_texto_en_dos_grupos_es_un_aviso_con_el_enlace_mas_nuevo(self):
        self.ficha(self.entrada(1, dias=3), self.entrada(2, dias=1))
        self.leads()
        self.assertEqual(Aviso.objects.get().enlace, URL.format(2))
        antes = Aviso.objects.get().creado
        self.leads()
        self.assertEqual(Aviso.objects.get().creado, antes)

    def test_textos_distintos_siguen_siendo_dos(self):
        self.ficha(self.entrada(1), self.entrada(2, "Se hace estampado textil en vinil para casacas y mochilas escolares."))
        self.leads()
        self.assertEqual(Aviso.objects.count(), 2)

    def test_dos_fichas_con_la_misma_publicacion_no_se_la_quitan(self):
        a = self.ficha(self.entrada(1))
        self.ficha(self.entrada(1), nombre="C")
        for _ in range(2):
            self.leads()
            self.assertEqual(Aviso.objects.get().perfil_id, a.pk)

    def test_el_oculto_por_moderacion_no_vuelve_con_otro_enlace(self):
        p = self.ficha(self.entrada(1))
        self.leads()
        Aviso.objects.update(estado="oculto")
        p.enlaces = [self.entrada(5, dias=0)]
        p.save()
        self.leads()
        self.assertEqual(Aviso.objects.get().estado, "oculto")

    def test_adopta_el_que_quedo_sin_ficha(self):
        Aviso.objects.create(origen="importado", origen_ref="hxl:vieja", tipo="servicio", titulo="x", detalle=TEXTO,
                             enlace=URL.format(1))
        p = self.ficha(self.entrada(1))
        self.leads()
        self.assertEqual(Aviso.objects.get().perfil_id, p.pk)

    def test_buzon_y_fichas_no_se_duplican(self):
        self.assertEqual(self.buzon(1)["confirmadas"], 1)
        self.leads()
        self.assertEqual(Aviso.objects.count(), 1)

    def test_buzon_renueva_el_vencido_si_lo_vuelven_a_publicar(self):
        self.buzon(1, contacto="907502789")
        Aviso.objects.update(creado=timezone.now() - timedelta(days=40), vence=timezone.now() - timedelta(days=26))
        self.buzon(2, id_="2", contacto="907502789")
        a = Aviso.objects.get()
        self.assertGreater(a.vence, timezone.now())
        self.assertEqual(a.enlace, URL.format(2))

    def test_personal_no_repite_el_que_ya_salio_por_otra_via(self):
        texto = "Se necesita remallador con experiencia para polos en San Juan de Lurigancho"
        Perfil.objects.create(origen_ref=ref_privada("hipertex:taller:r1"), tipo=Tipo.TALLER, nombre="T",
                              origen="importado", zona=Zona.objects.first())
        Aviso.objects.create(origen="importado", origen_ref="hxl:otra", tipo="personal", titulo=texto, detalle=texto,
                             enlace=URL.format(1), foto="anuncios/a.webp")
        hoy = timezone.localtime().strftime("%Y-%m-%d %H:%M")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.json"
            f.write_text(json.dumps([{"tipo": "taller", "clave": "r1", "tel": "", "da_servicio": False, "personal": [
                {"url": URL.format(n), "fecha": hoy, "img": "", "texto": texto} for n in (1, 2)]}]), encoding="utf-8")
            call_command("importar_avisos_personal", archivo=str(f), stdout=StringIO())
        self.assertEqual(Aviso.objects.filter(enlace=URL.format(1)).count(), 1)
        self.assertEqual(Aviso.objects.get(enlace=URL.format(1)).foto, "anuncios/a.webp")


class MarketplaceTests(TestCase):
    """Los de Marketplace llegaban sin nicho y sin su enlace: no entraban o quedaban sin contacto (24-12-2026)."""
    ITEM = "https://www.facebook.com/marketplace/item/123/"

    def buzon_mk(self, quitar=(), **extra):
        ruta = Path(tempfile.mkdtemp()) / "b.jsonl"
        dato = {"id": "mk", "nicho": "", "tipo": "servicio", "url": self.ITEM, "texto": TEXTO,
                "encontrado_en": "marketplace", "capturado": timezone.now().isoformat(), **extra}
        ruta.write_text(json.dumps({k: v for k, v in dato.items() if k not in quitar}) + "\n", encoding="utf-8")
        return sincronizar({"id": "d", "nichos": ["textil"], "tipos": {
            "servicio": {"clase": "aviso", "ficha": "proveedor", "aviso": "servicio", "dias": 14}}}, ruta)

    def test_sin_nicho_entra_con_su_enlace_y_su_ficha(self):
        self.assertEqual(self.buzon_mk()["confirmadas"], 1)
        a = Aviso.objects.get()
        self.assertEqual((a.enlace, a.perfil.enlaces[0]["url"]), (self.ITEM, self.ITEM))
        self.assertTrue(Aviso.vigentes().filter(pk=a.pk).exists())

    def test_reemplaza_la_copia_sin_ficha(self):
        Aviso.objects.create(origen="importado", origen_ref="hxl:vieja", tipo="servicio", titulo="x", detalle="otro",
                             enlace=self.ITEM)
        self.buzon_mk()
        self.assertIsNotNone(Aviso.objects.get().perfil_id)

    def test_anterior_a_la_etiqueta_entra_y_el_de_otro_nicho_no(self):
        self.assertEqual(self.buzon_mk(quitar=["nicho"], encontrado_en="publicacion", url=URL.format(5))["confirmadas"], 1)
        self.assertEqual(self.buzon_mk(id="z", nicho="", encontrado_en="publicacion")["procesadas"], 0)
        self.assertEqual(self.buzon_mk(id="y", nicho="nutricion")["procesadas"], 0)

    def test_lo_ajeno_al_rubro_no_entra_y_el_tapete_de_polos_si(self):
        for i, texto in enumerate(("Tapete de niños S/30 · La Victoria, LM Enviar mensaje",
                                   "REMATO hoy!!!! Máquina de Remo Semiprofesional S/499 · Surco, LM",
                                   "🔧 Molde para Corte de Codos de 90° en 3D S/5 · Surco, LM")):
            self.assertEqual(self.buzon_mk(id=f"a{i}", texto=texto)["descartadas"], 1, texto)
        self.assertEqual(self.buzon_mk(id="ok", texto="Tapete de hombro a hombro para polos S/1 · Comas, LM")["confirmadas"], 1)
