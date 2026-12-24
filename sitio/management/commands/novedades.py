"""Avisos al celular de «Para ti» (Percy 03-12-2026). Corre en la PC contra la base de la web (como «actualizacion»):

    manage.py novedades enviar            # avisa a quien tenga novedades (máx. 1 aviso cada HORAS_ENTRE h, de 8 a 21 h)
    manage.py novedades enviar --simular  # solo dice a quién avisaría
    manage.py novedades probar --usuario N
    manage.py novedades claves            # crea el par de claves VAPID (una sola vez)

Necesita la librería pywebpush en la PC (no en Vercel: la web solo guarda las suscripciones).
"""
import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

HORAS_ENTRE = 4
# council (negocio): el maquinista sin «Alerta al toque» (S/ 5) recibe UN resumen al día, desde las 17 h; la rapidez
# es lo que se cobra. Con la alerta (14-12-2026): un aviso por hora como máximo, y el WhatsApp le llega por la lista.
HORAS_ENTRE_ALERTA = 1
HORAS_ENTRE_MAQUINISTA = 20
HORA_RESUMEN_MAQUINISTA = 17
HORA_DESDE, HORA_HASTA = 8, 21
# council 03-12-2026: WhatsApp = un resumen al día (cada mensaje de plantilla cuesta); desde las 12 h.
HORAS_ENTRE_WHATSAPP = 20
HORA_WHATSAPP = 12


def _webpush():
    try:
        from pywebpush import WebPushException, webpush
    except ImportError as error:
        raise CommandError("Falta la librería pywebpush en la PC: .venv\\Scripts\\pip install pywebpush") from error
    return webpush, WebPushException


def mandar(suscripcion, datos):
    """True si salió; borra la suscripción si el navegador dice que ya no existe (404/410)."""
    webpush, WebPushException = _webpush()
    if not settings.VAPID_PRIVADO:
        raise CommandError("Falta VAPID_PRIVADO en .env.nube (crea las claves con: manage.py novedades claves)")
    try:
        webpush(subscription_info={"endpoint": suscripcion.endpoint, "keys": {"p256dh": suscripcion.p256dh, "auth": suscripcion.auth}},
                data=json.dumps(datos, ensure_ascii=False), vapid_private_key=settings.VAPID_PRIVADO,
                vapid_claims={"sub": settings.VAPID_CONTACTO}, ttl=6 * 3600, timeout=10,
                headers={"Urgency": "high"})  # sin esto, Android con ahorro de batería lo puede retrasar horas
        if suscripcion.fallos:
            type(suscripcion).objects.filter(pk=suscripcion.pk).update(fallos=0)
        return True
    except WebPushException as error:
        codigo = getattr(getattr(error, "response", None), "status_code", 0)
        if codigo in (404, 410) or suscripcion.fallos >= 5:
            suscripcion.delete()
        else:
            type(suscripcion).objects.filter(pk=suscripcion.pk).update(fallos=suscripcion.fallos + 1)
        return False


class Command(BaseCommand):
    help = "Avisos al celular de las novedades de «Para ti»."

    def add_arguments(self, parser):
        parser.add_argument("accion", choices=["enviar", "probar", "claves"])
        parser.add_argument("--simular", action="store_true")
        parser.add_argument("--usuario", type=int)
        parser.add_argument("--forzar-hora", action="store_true", help="Ignora el horario de 8 a 21 h")

    def handle(self, *args, accion, simular=False, usuario=None, forzar_hora=False, **kw):
        getattr(self, f"_{accion}")(simular=simular, usuario=usuario, forzar_hora=forzar_hora)

    def _claves(self, **kw):
        try:
            from py_vapid import Vapid01
            from py_vapid.utils import b64urlencode
            from cryptography.hazmat.primitives import serialization
        except ImportError as error:
            raise CommandError("Falta pywebpush (trae py_vapid): .venv\\Scripts\\pip install pywebpush") from error
        v = Vapid01()
        v.generate_keys()
        publico = b64urlencode(v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
        privado = b64urlencode(v.private_key.private_numbers().private_value.to_bytes(32, "big"))
        self.stdout.write("Agrega en .env.nube (PC):\n"
                          f"VAPID_PUBLICO={publico}\nVAPID_PRIVADO={privado}\n"
                          "y en Vercel (Production y Preview) solo VAPID_PUBLICO. La privada NUNCA va a Vercel ni al repo.")

    def _probar(self, usuario=None, **kw):
        from sitio.models import SuscripcionPush
        if not usuario:
            raise CommandError("Indica --usuario N")
        subs = list(SuscripcionPush.objects.filter(usuario_id=usuario))
        if not subs:
            raise CommandError("Esa cuenta no activó avisos en ningún celular.")
        ok = sum(mandar(s, {"title": "ChambaTex", "body": "Prueba: así te llegarán las novedades.", "url": "/para-ti/"}) for s in subs)
        self.stdout.write(f"Enviados {ok} de {len(subs)}")

    def _enviar(self, simular=False, forzar_hora=False, **kw):
        from chat.servicios import nuevos_del_grupo
        from cuentas.models import Usuario
        from django.urls import reverse
        from sitio import novedades
        from sitio.models import Novedad, SuscripcionPush
        ahora = timezone.localtime()
        if not forzar_hora and not (HORA_DESDE <= ahora.hour < HORA_HASTA):
            self.stdout.write(json.dumps({"enviados": 0, "motivo": "fuera de horario"}))
            return
        if not simular:
            _webpush()  # falla temprano y claro si falta la librería
        from sitio import whatsapp
        ids = set(SuscripcionPush.objects.values_list("usuario_id", flat=True))
        ids |= set(Novedad.objects.filter(whatsapp_si__isnull=False).values_list("usuario_id", flat=True))
        wa_listo = whatsapp.listo()
        enviados, avisados, por_whatsapp = 0, [], 0
        for u in Usuario.objects.filter(pk__in=list(ids), is_active=True):
            fila = Novedad.objects.filter(usuario=u).first()
            if fila and fila.whatsapp_si and wa_listo and (ahora.hour >= HORA_WHATSAPP or forzar_hora) and (
                    u.rol != "maquinista") and not (  # al maquinista el WhatsApp le llega con «Alerta al toque»
                    fila.whatsapp_avisado and (timezone.now() - fila.whatsapp_avisado).total_seconds() < HORAS_ENTRE_WHATSAPP * 3600):
                marca_wa = max([m for m in (fila.vistas_en, fila.whatsapp_avisado) if m], default=None)
                momento_wa = timezone.now()
                secs_wa = novedades.secciones(u, novedades.desde_para(u, marca_wa))
                n_wa = sum(x["n"] for x in secs_wa if x.get("clave") != "confianza")  # el recordatorio va solo por la campanita y el push
                if n_wa and not simular:
                    texto = novedades.texto_aviso(u, n_wa, secs_wa)["body"]
                    if whatsapp.enviar_plantilla(u.celular, [(u.nombre or "").split(" ")[0] or "hola", texto,
                                                             "https://www.chambatex.pe/para-ti/"]):
                        por_whatsapp += 1
                        Novedad.objects.filter(pk=fila.pk).update(whatsapp_avisado=momento_wa)
            if not SuscripcionPush.objects.filter(usuario=u).exists():
                continue
            horas = HORAS_ENTRE
            if u.rol == "maquinista":
                if novedades.tiene_alerta(u):
                    horas = HORAS_ENTRE_ALERTA
                elif ahora.hour < HORA_RESUMEN_MAQUINISTA and not forzar_hora:
                    continue
                else:
                    horas = HORAS_ENTRE_MAQUINISTA
            if fila and fila.avisado_en and (timezone.now() - fila.avisado_en).total_seconds() < horas * 3600:
                continue
            # nuevo = desde lo último que vio O desde el último aviso (no se repite lo ya avisado)
            marca = max([m for m in (fila.vistas_en if fila else None, fila.avisado_en if fila else None) if m], default=None)
            momento = timezone.now()  # antes de contar: lo que llegue después sale en el próximo aviso
            secs = novedades.secciones(u, novedades.desde_para(u, marca))
            respuestas_grupo = nuevos_del_grupo(
                u, solo_respuestas=True, desde=fila.avisado_en if fila else None,
            ).filter(creado__lte=momento).count()
            n = sum(x["n"] for x in secs) + respuestas_grupo
            if not n:
                continue
            solo_confianza = all(x.get("clave") == "confianza" for x in secs if x["n"])
            avisados.append({"usuario": u.pk, "n": n})
            if simular:
                continue
            if respuestas_grupo:
                datos = {"title": "Te respondieron en ChambaTex", "body": "Lee las respuestas en el grupo.",
                         "url": reverse("chat:grupo")}
            else:
                datos = novedades.texto_aviso(u, n, secs)
            if solo_confianza and not respuestas_grupo:  # Percy 07-12-2026: recordatorio semanal de completar la ficha o verificarse
                conf = next(x for x in secs if x.get("clave") == "confianza")
                datos = {"title": datos["title"], "url": conf["url_todos"],
                         "body": (f"A tu ficha le faltan {conf['n']} dato{'s' if conf['n'] != 1 else ''}: "
                                  f"{conf['items'][0]['titulo'].lower()}{' y más' if conf['n'] > 1 else ''}. "
                                  "Los clientes eligen al que muestra más.") if conf["titulo"] == "Completa tu ficha"
                                 else conf["items"][0]["titulo"] + ": los talleres responden primero a quien está verificado."}
            if sum(mandar(s, datos) for s in SuscripcionPush.objects.filter(usuario=u)):
                enviados += 1
                extra = {"ficha_recordada": momento} if not respuestas_grupo and any(
                    x.get("clave") == "confianza" and x["n"] for x in secs) else {}
                Novedad.objects.update_or_create(usuario=u, defaults={"avisado_en": momento, **extra})
        self.stdout.write(json.dumps({"enviados": enviados, "whatsapp": por_whatsapp, "con_novedades": len(avisados), "simulado": simular}))
