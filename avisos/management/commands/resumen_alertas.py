"""Resumen diario de «Alerta al toque» para pegar en las listas de difusión de WhatsApp (Percy 14-12-2026).

    manage.py resumen_alertas            # una vez al día, desde las 8: manda al Telegram del equipo un mensaje por oficio
    manage.py resumen_alertas --simular  # solo lo muestra
    manage.py resumen_alertas --forzar   # aunque hoy ya haya salido

Lo llama scripts/avisar_novedades.ps1 (cada hora). Si nadie tiene el plan, no manda nada. Nunca incluye celulares.
"""
from datetime import datetime, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

HORA_DESDE = 8


class Command(BaseCommand):
    help = "Manda al Telegram del equipo el resumen de chambas por oficio para las listas de difusión."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true")
        parser.add_argument("--forzar", action="store_true")

    def handle(self, *args, simular=False, forzar=False, **kw):
        from avisos import alertas
        from sitio.notificaciones import avisar_telegram, enlace_admin
        ahora = timezone.localtime()
        marca = settings.BASE_DIR / "datos" / "resumen_alertas.txt"
        anterior = _leer(marca)
        if not (simular or forzar) and (ahora.hour < HORA_DESDE or (anterior and timezone.localtime(anterior).date() == ahora.date())):
            self.stdout.write("resumen: hoy no toca todavía o ya salió")
            return
        # desde el último que salió (si la PC estuvo apagada no se pierde nada), máximo 3 días
        desde = max(anterior or ahora - timedelta(days=1), ahora - timedelta(days=3))
        listas, t = alertas.resumen(desde), alertas.tareas()
        if not listas and not any(t.values()):
            self.stdout.write("resumen: nadie tiene la alerta")
            return
        panel = enlace_admin("avisos", "suscripcion", 0).replace("/0/change/", f"/?plan__codigo={alertas.PLAN_ALERTA}")
        partes = [f"{o}: {d['personas']} persona(s), " + (f"{d['chambas']} chamba(s)" if d["chambas"] else "hoy sin chambas nuevas")
                  for o, d in listas.items()]
        pendientes = [f"{n}: {t[k]}" for k, n in (("agregar", "Agregar a su lista"), ("cambiar", "Cambiar de lista"), ("sacar", "Sacar"),
                                                  ("revisar", "⚠️ Pagaron y no tienen oficio"),
                                                  ("por_vencer", f"Vencen en {alertas.DIAS_RENOVAR} días")) if t[k]]
        cabecera = ("📋 Resumen de «Alerta al toque». Copia cada mensaje en la lista de difusión de su oficio.\n\n" + "\n".join(partes)
                    + ("\n\n" + "\n".join(pendientes) if pendientes else "") + f"\n\n{panel}")
        mensajes = [cabecera] + [d["texto"] for d in listas.values() if d["texto"]]
        if simular:
            self.stdout.write("\n\n-----\n\n".join(mensajes))
            return
        salieron = sum(bool(avisar_telegram(m)) for m in mensajes)
        if salieron < len(mensajes):  # no se marca: la siguiente hora lo reintenta
            raise CommandError(f"resumen: solo salieron {salieron} de {len(mensajes)} mensajes. Revisa TELEGRAM_TOKEN y TELEGRAM_CHAT_ID.")
        marca.parent.mkdir(exist_ok=True)
        marca.write_text(ahora.isoformat(), encoding="utf-8")
        self.stdout.write(f"resumen: {salieron} mensajes")


def _leer(marca):
    try:
        return datetime.fromisoformat(marca.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
