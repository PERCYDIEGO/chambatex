"""Resumen diario de «Alerta al toque» para pegar en las listas de difusión de WhatsApp (Percy 14-12-2026).

    manage.py resumen_alertas            # una vez al día, desde las 8: manda al Telegram del equipo un mensaje por oficio
    manage.py resumen_alertas --simular  # solo lo muestra
    manage.py resumen_alertas --forzar   # aunque hoy ya haya salido

Lo llama scripts/avisar_novedades.ps1 (cada hora). Si nadie tiene el plan, no manda nada. Nunca incluye celulares.
"""
from django.conf import settings
from django.core.management.base import BaseCommand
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
        hoy = ahora.date().isoformat()
        if not (simular or forzar):
            if ahora.hour < HORA_DESDE or (marca.exists() and marca.read_text(encoding="utf-8").strip() == hoy):
                self.stdout.write("resumen: hoy no toca todavía o ya salió")
                return
        listas, c = alertas.resumen(), alertas.cambios()
        if not listas and not c["sacar"]:
            self.stdout.write("resumen: nadie tiene la alerta")
            return
        panel = enlace_admin("avisos", "suscripcion", 0).replace("/0/change/", f"/?plan__codigo={alertas.PLAN_ALERTA}")
        partes = [f"{o}: {d['personas']} persona(s), " + (f"{d['chambas']} chamba(s)" if d["chambas"] else "hoy sin chambas nuevas")
                  for o, d in listas.items()]
        cabecera = ("📋 Resumen de «Alerta al toque». Copia cada mensaje en la lista de difusión de su oficio.\n\n" + "\n".join(partes)
                    + f"\n\nAgregar a las listas: {c['agregar']} · Sacar: {c['sacar']} · Vencen en {alertas.DIAS_RENOVAR} días: {c['por_vencer']}\n{panel}")
        mensajes = [cabecera] + [d["texto"] for d in listas.values() if d["texto"]]
        if simular:
            self.stdout.write("\n\n-----\n\n".join(mensajes))
            return
        salieron = sum(bool(avisar_telegram(m)) for m in mensajes)
        if salieron == len(mensajes):
            marca.parent.mkdir(exist_ok=True)
            marca.write_text(hoy, encoding="utf-8")
        self.stdout.write(f"resumen: {salieron} de {len(mensajes)} mensajes")
