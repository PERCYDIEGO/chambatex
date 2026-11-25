"""Turnos de la carga de leads (Percy 24-11-2026). Lo usa scripts/vigilar_actualizacion.ps1 contra la BD de la nube.

    manage.py actualizacion turno [--cada-horas 3]   → código 0 e imprime el id si toca actualizar ahora; 3 si no
    manage.py actualizacion terminar --id N --estado ok|error --archivo registro.txt

El turno marca el latido de la PC (Configuracion.pc_latido): el admin muestra si la PC está prendida.
"""
import re
import sys
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from sitio.models import Actualizacion, Configuracion

NADA = 3  # código de salida: no toca actualizar
COLGADA = timedelta(hours=1)  # una «corriendo» de más de 1 h (el límite de la tarea) se dio por perdida (la PC se apagó a la mitad)
# el registro no debería traer celulares, pero por si acaso: series de 7+ dígitos se tapan
RE_NUMERO = re.compile(r"(?<!\d)(?:\+?51[\s.\-]?)?9(?:[\s.\-]?\d){8}(?!\d)")  # celular peruano (no fechas)


def resumir(lineas):
    """De las líneas del registro de sincronizar_hipertex a «Fichas: 12 nuevas, 1,700 al día · Avisos: 3 nuevos»."""
    texto = " ".join(lineas)
    partes = []
    m = [x for x in re.finditer(r"Creadas (\d+), actualizadas (\d+)", texto)]
    if m:
        c, a = m[-1].groups()  # la última es la de la nube
        partes.append(f"Fichas: {c} nuevas, {int(a):,} revisadas")
    m = [x for x in re.finditer(r"Avisos de personal: creados (\d+)", texto)]
    if m:
        partes.append(f"Avisos de personal: {m[-1].group(1)} nuevos")
    if "ya hay otra sincronización corriendo" in texto:
        partes.append("Se saltó: ya había otra corriendo")
    if "NUBE OMITIDA" in texto:
        partes.append("No se subió a la web: faltan migraciones en la nube")
    return " · ".join(partes)[:300]


class Command(BaseCommand):
    help = "Turnos de la carga de leads del buscador a la web (lo usa la PC)"

    def add_arguments(self, parser):
        parser.add_argument("accion", choices=["turno", "progreso", "terminar"])
        parser.add_argument("--cada-horas", type=float, default=3)
        parser.add_argument("--id", type=int)
        parser.add_argument("--porcentaje", type=int, default=0)
        parser.add_argument("--etapa", default="")
        parser.add_argument("--estado", choices=["ok", "error"], default="ok")
        parser.add_argument("--archivo", help="Registro de la corrida (texto)")

    def handle(self, *args, **o):
        if o["accion"] == "turno":
            sys.exit(self.turno(o["cada_horas"]))
        if o["accion"] == "progreso":
            self.progreso(o)
            return
        self.terminar(o)

    @transaction.atomic
    def turno(self, cada_horas):
        ahora = timezone.now()
        Configuracion.objects.get_or_create(pk=1)
        Configuracion.objects.filter(pk=1).update(pc_latido=ahora)
        qs = Actualizacion.objects.select_for_update()
        corriendo = qs.filter(estado=Actualizacion.Estado.CORRIENDO).first()
        if corriendo and corriendo.inicio and ahora - corriendo.inicio < COLGADA:
            return NADA
        if corriendo:
            corriendo.estado, corriendo.fin = Actualizacion.Estado.ERROR, ahora
            corriendo.resumen = "No terminó (la PC se apagó, se cortó internet o se colgó). Se vuelve a intentar."
            corriendo.save()
        pedida = qs.filter(estado=Actualizacion.Estado.PEDIDA).order_by("pedida").first()
        if pedida is None and corriendo:  # la cortada se reintenta ya, sin esperar las 3 horas
            pedida = Actualizacion(origen=corriendo.origen, pedida_por=corriendo.pedida_por, pedida=ahora)
        if pedida is None:
            ultima = Actualizacion.objects.exclude(estado=Actualizacion.Estado.PEDIDA).exclude(inicio=None).order_by("-inicio").first()
            if ultima and ahora - ultima.inicio < timedelta(hours=cada_horas):
                return NADA
            pedida = Actualizacion(origen=Actualizacion.Origen.AUTO, pedida=ahora)
        pedida.estado, pedida.inicio = Actualizacion.Estado.CORRIENDO, ahora
        pedida.progreso, pedida.etapa, pedida.progreso_actualizado = 0, "Preparando la PC", ahora
        pedida.save()
        self.stdout.write(str(pedida.pk))
        return 0

    def progreso(self, o):
        if o["id"] is None:
            raise CommandError("Falta --id para anotar el avance")
        act = Actualizacion.objects.filter(pk=o["id"], estado=Actualizacion.Estado.CORRIENDO).first()
        if act is None:
            return
        porcentaje = max(0, min(100, o["porcentaje"]))
        ahora = timezone.now()
        if (porcentaje <= act.progreso and act.progreso_actualizado
                and ahora - act.progreso_actualizado < timedelta(seconds=15)):
            return
        act.progreso = max(act.progreso, porcentaje)
        act.etapa = o["etapa"][:120]
        act.progreso_actualizado = ahora
        act.save(update_fields=["progreso", "etapa", "progreso_actualizado"])
        self.stdout.write(f"{porcentaje}% {act.etapa}")

    def terminar(self, o):
        act = Actualizacion.objects.filter(pk=o["id"]).first()
        if act is None:
            raise CommandError("No existe esa actualización")
        lineas = []
        if o["archivo"] and Path(o["archivo"]).is_file():
            crudo = Path(o["archivo"]).read_text(encoding="utf-8-sig", errors="replace")
            lineas = [RE_NUMERO.sub("(oculto)", x.strip()) for x in crudo.splitlines()
                      if x.strip() and not x.strip().startswith("PROGRESO|")]
        error = o["estado"] == "error" or any(" ERROR" in x or "NUBE OMITIDA" in x for x in lineas)
        act.estado = Actualizacion.Estado.ERROR if error else Actualizacion.Estado.OK
        act.fin = timezone.now()
        act.progreso = 0 if error else 100
        act.etapa = "Con error" if error else "Lista"
        act.progreso_actualizado = act.fin
        act.resumen = resumir(lineas) or ("Terminó con error: mira el detalle" if error else "Sin cambios")
        act.detalle = "\n".join(lineas[-15:])[:4000]
        act.save()
        Configuracion.objects.filter(pk=1).update(pc_latido=act.fin)
        self.stdout.write(act.resumen)
