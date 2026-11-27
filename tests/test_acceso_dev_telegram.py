from django.core.cache import cache
from django.core.signing import dumps
from django.test import TestCase, override_settings

from cuentas.models import Usuario


@override_settings(DEBUG=True, TELEGRAM_CHAT_ID="4321", ADMIN_RUTA="panel-dev")
class AccesoDevTelegramTests(TestCase):
    def setUp(self):
        cache.clear()
        self.usuario = Usuario.objects.create_superuser("999000003", "Percy", "DemoYape2026!")

    def token(self, chat="4321", usuario=None, destino="/panel-dev/avisos/pago/1/change/"):
        return dumps({"chat": chat, "user": usuario or self.usuario.pk, "next": destino}, salt="chambatex-dev-telegram")

    def test_entra_sin_clave_y_el_token_es_de_un_solo_uso(self):
        respuesta = self.client.get("/dev-tg/{}/".format(self.token()))
        self.assertRedirects(respuesta, "/panel-dev/avisos/pago/1/change/", fetch_redirect_response=False)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.usuario.pk))
        self.assertEqual(self.client.get("/dev-tg/{}/".format(self.token())).status_code, 404)

    def test_rechaza_chat_destino_y_produccion(self):
        self.assertEqual(self.client.get("/dev-tg/{}/".format(self.token(chat="9999"))).status_code, 404)
        self.assertEqual(self.client.get("/dev-tg/{}/".format(self.token(destino="/cuenta/"))).status_code, 404)
        with override_settings(DEBUG=False):
            self.assertEqual(self.client.get("/dev-tg/{}/".format(self.token())).status_code, 404)
