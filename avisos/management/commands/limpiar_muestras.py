"""Borra videos de muestra subidos directo que nunca llegaron a un aviso (más de 24 h). Council 03-12-2026."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from avisos.models import AvisoAdjunto
from avisos.muestras import almacen_videos


class Command(BaseCommand):
    help = "Borra videos huérfanos de muestras/u*/ con más de 24 horas."

    def handle(self, *args, **o):
        alm = almacen_videos()
        if not hasattr(alm, "_pedir"):
            self.stdout.write("Sin Supabase: nada que limpiar.")
            return
        import json
        datos = json.dumps({"prefix": "muestras", "limit": 1000}).encode()
        with alm._pedir("POST", f"/object/list/{alm.bucket}", datos, "application/json") as r:
            carpetas = [x["name"] for x in json.load(r) if not x.get("id")]
        limite, borrados = timezone.now() - timedelta(hours=24), 0
        usados = set(AvisoAdjunto.objects.filter(archivo__startswith="muestras/u").values_list("archivo", flat=True))
        for c in carpetas:
            datos = json.dumps({"prefix": f"muestras/{c}", "limit": 1000}).encode()
            with alm._pedir("POST", f"/object/list/{alm.bucket}", datos, "application/json") as r:
                for x in json.load(r):
                    ruta = f"muestras/{c}/{x['name']}"
                    creado = x.get("created_at") or ""
                    if x.get("id") and ruta not in usados and creado and creado < limite.isoformat():
                        alm.delete(ruta)
                        borrados += 1
        self.stdout.write(f"Videos huérfanos borrados: {borrados}")
