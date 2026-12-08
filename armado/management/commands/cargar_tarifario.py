"""Carga el tarifario de armado (armado/datos/tarifario_2026.json): prendas, operaciones en orden,
máquina y precio de taller POR PRENDA. Se puede correr varias veces: deja cada receta igual al archivo.

    python manage.py cargar_tarifario [--archivo ruta.json] [--simular]

Solo toca las prendas que vienen en el archivo; las demás quedan como estaban.
"""
import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from armado.models import OperacionArmado, PrendaArmado, RecetaOperacion, RecetaPrenda
from directorio.models import Prenda

ARCHIVO = Path(__file__).resolve().parents[2] / "datos" / "tarifario_2026.json"


def _dec(v):
    return None if v is None else Decimal(str(v))


class Command(BaseCommand):
    help = "Carga el tarifario de armado por prenda desde un JSON"

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(ARCHIVO))
        parser.add_argument("--simular", action="store_true", help="Muestra lo que haría sin guardar")

    def handle(self, *args, archivo, simular, **opts):
        datos = json.loads(Path(archivo).read_text(encoding="utf-8"))
        with transaction.atomic():
            for i, p in enumerate(datos["prendas"], start=1):
                self._prenda(p, i, datos.get("metodo", ""))
            if simular:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING("Simulación: no se guardó nada."))
        self.stdout.write(self.style.SUCCESS(f"Tarifario cargado: {len(datos['prendas'])} prendas."))

    def _prenda(self, p, orden, metodo):
        pa = PrendaArmado.objects.filter(codigo=p["codigo"]).first()
        if pa is None:
            catalogo = None
            if p.get("catalogo"):
                cat = Prenda.objects.filter(nombre=p["catalogo"]).first()
                if cat and not PrendaArmado.objects.filter(prenda_catalogo=cat).exists():
                    catalogo = cat
            pa = PrendaArmado(codigo=p["codigo"], prenda_catalogo=catalogo)
        pa.nombre = p["nombre"]
        pa.silueta = p.get("silueta", "")
        pa.icono = p.get("icono") or pa.icono or "t-shirt"
        pa.descripcion = p.get("descripcion", "")
        pa.orden = orden
        pa.activa = True
        pa.save()

        receta, _ = RecetaPrenda.objects.get_or_create(prenda=pa)
        receta.recetaoperacion_set.all().delete()
        total = Decimal("0")
        for op in p["operaciones"]:
            codigo = f"t{op['orden']:02d}-{slugify(op['nombre'])}"[:60]
            operacion, _ = OperacionArmado.objects.update_or_create(
                prenda=pa, codigo=codigo,
                defaults={"nombre": op["nombre"][:100], "orden": op["orden"], "grupo": OperacionArmado.Grupo.COSTURA,
                          "icono": "needle", "activa": True, "es_obligatoria": True, "veces_default": 1},
            )
            precio = _dec(op["precio"])
            RecetaOperacion.objects.create(
                receta=receta, operacion=operacion, veces=1, orden=op["orden"], precio=precio,
                maquina=(op.get("maquina") or "")[:80], minutos=_dec(op.get("minutos")), zona=op.get("zona") or "",
            )
            total += precio or 0
        # Operaciones de una carga anterior que ya no están en el archivo
        # (solo códigos propios «t01-…»: las operaciones del sembrado cuelgan del polo y las usan otras prendas)
        OperacionArmado.objects.filter(prenda=pa, codigo__regex=r"^t[0-9]{2}-").exclude(recetaoperacion__receta=receta).delete()
        receta.total_operaciones = len(p["operaciones"])
        receta.costo_referencia_total = total
        receta.fuente = p.get("fuente", "")[:200] if not p.get("fuente", "").startswith("http") else ""
        receta.fuente_url = p["fuente"] if p.get("fuente", "").startswith("http") else ""
        receta.tipo_fuente = p.get("tipo_fuente", "")[:40]
        receta.save()
        self.stdout.write(f"  [OK] {pa.nombre_mostrar}: {receta.total_operaciones} operaciones, S/ {total:.2f} ({receta.tipo_fuente})")
