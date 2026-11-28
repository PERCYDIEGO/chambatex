from unittest.mock import patch

from django.test import TestCase

from avisos.models import Aviso
from cuentas.models import Usuario


class AvisoEsperaTelegramTests(TestCase):
    """Claude 27-11-2026: aviso en espera de confirmar celular → Telegram al equipo, sin celular en el texto."""

    def test_aviso_en_espera_avisa_por_telegram(self):
        u = Usuario.objects.create_user("987654321", "Ana Prueba", celular_verificado=False)
        with patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            av = Aviso.objects.create(autor=u, tipo=Aviso.Tipo.TALLER, titulo="Busco taller para 500 polos",
                                      detalle="x", estado=Aviso.Estado.ESPERA)
        textos = [c.args[0] for c in tg.call_args_list]
        texto = next(t for t in textos if "esperando confirmar" in t)
        self.assertIn(f"Aviso #{av.pk}", texto)
        self.assertIn(f"Cuenta #{u.pk}", texto)
        self.assertIn(f"/cuentas/usuario/{u.pk}/change/", texto)
        self.assertNotIn("987654321", texto)

    def test_aviso_activo_o_editado_no_avisa(self):
        u = Usuario.objects.create_user("987654322", "Beto Prueba", celular_verificado=True)
        with patch("sitio.notificaciones.avisar_telegram") as tg, self.captureOnCommitCallbacks(execute=True):
            av = Aviso.objects.create(autor=u, tipo=Aviso.Tipo.TALLER, titulo="t", detalle="x")
            av.estado = Aviso.Estado.ESPERA
            av.save()
        self.assertFalse(any("esperando confirmar" in c.args[0] for c in tg.call_args_list))
