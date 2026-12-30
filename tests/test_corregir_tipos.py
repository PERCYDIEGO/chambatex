"""Percy 28-12-2026: lo que se corrige en el monitor llega a la web, y el equipo ve la imagen original del lead."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from avisos.models import Aviso, PedidoVisto
from directorio.models import Contacto, Perfil
from sitio import buzon_consumidor as B
from sitio.models import RecepcionBuzon

TEXTO = "Taller ofrece servicio de corte y confección de polos camiseros y cuello redondo en La Victoria. 987654321"


class CorregirTiposTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.ruta = self.dir / "buzon.jsonl"
        (self.dir / "registro_cuentas.json").write_text("{}", encoding="utf-8")
        for p in (patch.object(B, "ruta_registro", return_value=self.dir / "registro_cuentas.json"),
                  patch.object(B, "fotos_del_lote", return_value={}),
                  patch.object(B, "detalles_monitor", return_value=B.detalles_monitor()),
                  patch("directorio.management.commands.importar_hipertex.MINIATURAS", self.dir)):
            p.start()
            self.addCleanup(p.stop)
        self.destino = {"id": "d", "nichos": ["n"], "tipos": {
            "cliente": {"clase": "pedido", "dias": 14},
            "taller": {"clase": "aviso", "ficha": "taller", "aviso": "servicio", "dias": 14},
            "servicio": {"clase": "aviso", "ficha": "proveedor", "aviso": "servicio", "dias": 14},
            "compra_maquina": {"clase": "aviso", "aviso": "compra", "categoria": "maquina", "dias": 30},
            "maquina": {"clase": "aviso", "ficha": "tienda", "aviso": "venta", "categoria": "maquina", "dias": 30}}}

    def lead(self, tipo, **mas):
        d = {"id": "a1", "nicho": "n", "red": "facebook", "tipo": tipo, "texto": TEXTO, "contacto": "987654321",
             "prendas": "polos", "encontrado_en": "publicacion", "capturado": timezone.now().isoformat(),
             "url": "https://www.facebook.com/groups/123/posts/456/", **mas}
        with self.ruta.open("a", encoding="utf-8") as f:
            f.write(json.dumps(d) + "\n")
        return d

    def corregir(self, **tipos):
        (self.dir / "tipos_corregidos.json").write_text(json.dumps(tipos), encoding="utf-8")

    def carga(self):
        r = B.corregir_tipos(self.destino, self.ruta, aplicar=True)
        s = B.sincronizar(self.destino, self.ruta)
        self.assertEqual(s["errores"], 0)
        return r

    def test_pedido_que_era_taller_se_oculta_y_sale_como_servicio(self):
        self.lead("cliente")
        self.carga()
        pedido = PedidoVisto.objects.get(oculto=False)
        self.corregir(a1="taller")
        self.assertEqual(B.corregir_tipos(self.destino, self.ruta)["pedidos"], [pedido.pk])
        pedido.refresh_from_db()
        self.assertFalse(pedido.oculto)  # sin aplicar no cambia nada
        self.carga()
        pedido.refresh_from_db()
        self.assertTrue(pedido.oculto)
        aviso = Aviso.objects.get(estado=Aviso.Estado.ACTIVO)
        self.assertEqual((aviso.tipo, aviso.perfil.tipo), ("servicio", "taller"))
        self.assertEqual(self.carga()["leads"], 0)  # la vuelta siguiente ya no lo toca

    def test_aviso_que_era_cliente_pasa_a_pedidos_y_apaga_su_ficha(self):
        self.lead("taller", texto="Busco taller para confección de polos en Lima, 200 unidades. 987654321")
        self.carga()
        ficha = Perfil.objects.get()
        self.corregir(a1="cliente")
        self.carga()
        self.assertFalse(Aviso.objects.filter(estado=Aviso.Estado.ACTIVO).exists())
        self.assertEqual(PedidoVisto.objects.filter(oculto=False).count(), 1)
        ficha.refresh_from_db()
        self.assertEqual((ficha.activo, ficha.oculto_por), (False, "sync"))

    def test_mismo_enlace_no_cae_en_el_aviso_equivocado(self):
        self.lead("maquina", texto="Busco comprar remalladora usada en buen estado en Lima. 987654321")
        self.carga()
        viejo = Aviso.objects.get()
        self.corregir(a1="compra_maquina")
        self.carga()
        viejo.refresh_from_db()
        self.assertEqual(viejo.estado, Aviso.Estado.OCULTO)
        nuevo = Aviso.objects.get(estado=Aviso.Estado.ACTIVO)
        self.assertEqual((nuevo.tipo, nuevo.categoria), ("compra", "maquina"))
        self.assertEqual(self.carga()["leads"], 0)

    def test_servicio_que_era_personal_sale_como_personal(self):
        """28-12-2026: el lead volvía a caer en su copia equivocada, ya oculta, por tener la misma huella de texto."""
        self.destino["tipos"]["personal"] = {"clase": "aviso", "ficha": "personal", "aviso": "personal", "dias": 30}
        texto = "Necesito costurero urgente en San Juan de Lurigancho"
        self.lead("servicio", texto=texto)
        self.carga()
        viejo = Aviso.objects.get()
        huella = "hxl:" + B.hashlib.sha1(f"0|{viejo.detalle[:120]}".encode()).hexdigest()[:40]
        Aviso.objects.update(origen_ref=huella)  # así los dejó importar_avisos_leads en producción
        self.corregir(a1="personal")
        self.carga()
        viejo.refresh_from_db()
        self.assertEqual(viejo.estado, Aviso.Estado.OCULTO)
        nuevo = Aviso.objects.get(estado=Aviso.Estado.ACTIVO)
        self.assertEqual((nuevo.tipo, nuevo.origen_ref), ("personal", huella))
        self.assertEqual(RecepcionBuzon.objects.get().objeto_id, nuevo.pk)
        self.assertEqual(self.carga()["leads"], 0)

    def test_no_toca_lo_que_ya_tiene_dueno(self):
        self.lead("servicio")
        self.carga()
        dueno = get_user_model().objects.create(celular="911111111", nombre="Ana")
        Perfil.objects.update(dueno=dueno)
        self.corregir(a1="cliente")
        self.assertEqual(self.carga()["leads"], 0)
        self.assertEqual(Aviso.objects.get().estado, Aviso.Estado.ACTIVO)

    def test_ficha_con_actividad_no_se_apaga(self):
        self.lead("taller")
        self.carga()
        ficha = Perfil.objects.get()
        Contacto.objects.create(perfil=ficha, usuario=get_user_model().objects.create(celular="911111111", nombre="Ana"))
        self.corregir(a1="cliente")
        self.carga()
        ficha.refresh_from_db()
        self.assertTrue(ficha.activo)
        self.assertFalse(Aviso.objects.filter(estado=Aviso.Estado.ACTIVO).exists())

    def test_reabre_a_los_hermanos_y_un_lead_raro_no_detiene_la_carga(self):
        self.lead("cliente")
        self.carga()
        r = RecepcionBuzon.objects.get()
        r.pk, r.origen_id = None, "a2"  # otro lead que cayó en el mismo pedido
        r._state.adding = True
        r.save()
        self.corregir(a1="taller")
        with patch.object(B, "completar", side_effect=ValueError):
            self.assertEqual(B.corregir_tipos(self.destino, self.ruta)["leads"], 0)
        self.assertEqual(B.corregir_tipos(self.destino, self.ruta)["leads"], 2)

    def test_original_solo_para_el_equipo(self):
        d = self.lead("cliente")
        self.carga()
        clave = B.hashlib.sha1(d["url"].rstrip("/").encode()).hexdigest()[:16]
        Image.new("RGB", (60, 40), "red").save(self.dir / f"{clave}.jpg")
        privado = self.dir / "privado"
        conf = {**B.settings.STORAGES, "privado": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                                                   "OPTIONS": {"location": str(privado)}}}
        with override_settings(STORAGES=conf):
            self.assertEqual(B.guardar_originales(self.destino, self.ruta), 1)
            self.assertEqual(B.guardar_originales(self.destino, self.ruta), 0)
            pk = RecepcionBuzon.objects.get().objeto_id
            self.assertTrue(storages["privado"].exists(f"leads/pedido-{pk}.webp"))
            url = f"/privado/leads/pedido-{pk}.webp"
            self.assertEqual(self.client.get(url).status_code, 302)
            U = get_user_model()
            self.client.force_login(U.objects.create(celular="922222222", nombre="Taller"))
            self.assertEqual(self.client.get(url).status_code, 302)
            self.client.force_login(U.objects.create(celular="933333333", nombre="Equipo", is_staff=True))
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200)
            r.close()
            PedidoVisto.objects.update(oculto=True)
            B.guardar_originales(self.destino, self.ruta)
            self.assertFalse(storages["privado"].exists(f"leads/pedido-{pk}.webp"))  # no se guarda de más
