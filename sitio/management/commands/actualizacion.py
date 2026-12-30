"""Turnos de la carga de leads (Percy 24-11-2026). Lo usa scripts/vigilar_actualizacion.ps1 contra la BD de la nube.

    manage.py actualizacion turno [--cada-horas 3]   → código 0 e imprime el id si toca actualizar ahora; 3 si no
    manage.py actualizacion terminar --id N --estado ok|error --archivo registro.txt

El turno marca el latido de la PC (Configuracion.pc_latido): el admin muestra si la PC está prendida.
"""
import re
import sys
from datetime import timedelta
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from sitio.models import Actualizacion, Configuracion
from sitio.notificaciones import avisar_telegram

HITOS = (10, 25, 50, 75, 90)
NADA = 3  # código de salida: no toca actualizar
COLGADA = timedelta(hours=1)  # una «corriendo» de más de 1 h (el límite de la tarea) se dio por perdida (la PC se apagó a la mitad)
# el registro no debería traer celulares, pero por si acaso: series de 7+ dígitos se tapan
RE_NUMERO = re.compile(r"(?<!\d)(?:\+?51[\s.\-]?)?9(?:[\s.\-]?\d){8}(?!\d)")  # celular peruano (no fechas)


def resumir(lineas):
    """De las líneas del registro de sincronizar_fuentes a «Fichas: 12 nuevas, 1,700 al día · Avisos: 3 nuevos»."""
    texto = " ".join(lineas)
    partes = []
    m = [x for x in re.finditer(r"Creadas (\d+), actualizadas (\d+)", texto)]
    if m:
        c, a = m[-1].groups()  # la última es la de la nube
        partes.append(f"Fichas: {c} nuevas, {int(a):,} revisadas")
    m = [x for x in re.finditer(r"Avisos de personal: creados (\d+)", texto)]
    if m:
        partes.append(f"Avisos de personal: {m[-1].group(1)} nuevos")
    if "ya hay otra sincronizaci" in texto:  # con o sin tilde
        partes.append("Se saltó: ya había otra corriendo")
    if "NUBE OMITIDA" in texto:
        partes.append("No se subió a la web: faltan migraciones en la nube")
    return " · ".join(partes)[:300]


# Percy 14-12-2026: «que se actualice cada 30 min siempre y cuando haya leads nuevos; si hay 0, ¿para qué cargar?»
# La huella es el número de líneas de los archivos donde los lectores guardan leads. Si no cambió desde la última
# carga automática, el turno automático no corre. Las cargas pedidas a mano (botón/Telegram) siempre corren.
HUELLA = Path(__file__).resolve().parents[3] / "datos" / "huella_carga.json"
JSON_EXPORTAR = Path(__file__).resolve().parents[3] / "datos" / "fuentes.json"


def huella_leads():
    """{archivo: líneas}; None si no se pudo leer ninguno (entonces no se bloquea la carga)."""
    out = {}
    from sitio.buzon_consumidor import configuracion
    _, buzon = configuracion()
    for f in [buzon]:
        try:
            with open(f, "rb") as fh:
                out[f.name] = sum(1 for _ in fh)
        except OSError:
            pass
    return out or None


def hay_leads_nuevos():
    import json
    ahora = huella_leads()
    if ahora is None:
        return True
    try:
        antes = json.loads(HUELLA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return ahora != antes


def guardar_huella():
    import json
    h = huella_leads()
    if h is not None:
        HUELLA.write_text(json.dumps(h), encoding="utf-8")


class Command(BaseCommand):
    help = "Turnos de la carga de leads del buscador a la web (lo usa la PC)"

    def add_arguments(self, parser):
        parser.add_argument("accion", choices=["turno", "progreso", "terminar", "pedir", "consultar", "ultima", "avisar",
                                              "frecuencia"])
        # Sin --cada-horas, el turno usa Configuracion.actualizar_cada_min (Telegram ⏱️ / admin).
        parser.add_argument("--cada-horas", type=float, default=None)
        parser.add_argument("--minutos", type=int, default=None, help="frecuencia: nuevo valor (0 = solo a mano)")
        parser.add_argument("--id", type=int)
        parser.add_argument("--porcentaje", type=int, default=0)
        parser.add_argument("--etapa", default="")
        parser.add_argument("--estado", choices=["ok", "error"], default="ok")
        parser.add_argument("--archivo", help="Registro de la corrida (texto)")
        parser.add_argument("--texto", default="", help="Texto para la acción avisar")

    def handle(self, *args, **o):
        if o["accion"] == "turno":
            sys.exit(self.turno(o["cada_horas"]))
        if o["accion"] == "frecuencia":
            self.frecuencia(o["minutos"])
            return
        if o["accion"] == "progreso":
            self.progreso(o)
            return
        if o["accion"] == "pedir":
            self.pedir()
            return
        if o["accion"] == "consultar":
            self.consultar()
            return
        if o["accion"] == "ultima":
            self.ultima()
            return
        if o["accion"] == "avisar":
            avisar_telegram(o["texto"] or "")
            return
        self.terminar(o)

    def pedir(self):
        activa = Actualizacion.objects.filter(
            estado__in=[Actualizacion.Estado.PEDIDA, Actualizacion.Estado.CORRIENDO]
        ).order_by("-pk").first()
        if activa:
            self.stdout.write(f"{activa.pk}|existente")
            return
        act = Actualizacion.objects.create(origen=Actualizacion.Origen.BOTON)
        self.stdout.write(f"{act.pk}|nueva")

    def consultar(self):
        act = Actualizacion.objects.filter(
            estado__in=[Actualizacion.Estado.PEDIDA, Actualizacion.Estado.CORRIENDO]
        ).order_by("-pk").first() or Actualizacion.objects.order_by("-pk").first()
        if act is None:
            self.stdout.write("NADA")
            return
        self.stdout.write(f"{act.pk}|{act.estado}|{act.progreso}|{act.etapa}|{act.get_estado_display()}")

    def ultima(self):
        """Fecha local de la última carga correcta, para el botón Estado del bot de Telegram."""
        act = Actualizacion.objects.filter(
            estado=Actualizacion.Estado.OK, fin__isnull=False
        ).order_by("-fin").first()
        if act is None:
            self.stdout.write("NADA")
            return
        fin = timezone.localtime(act.fin)
        self.stdout.write(f"{fin:%d/%m/%Y %H:%M}|{act.resumen or act.etapa}")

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
        if pedida is None and cada_horas is None:
            minutos = Configuracion.objects.filter(pk=1).values_list("actualizar_cada_min", flat=True).first()
            minutos = 30 if minutos is None else minutos
            if minutos <= 0:
                return NADA  # pausado: solo cargas pedidas a mano
            cada_horas = minutos / 60
        if pedida is None:
            ultima = Actualizacion.objects.exclude(estado=Actualizacion.Estado.PEDIDA).exclude(inicio=None).order_by("-inicio").first()
            momento = ahora.replace(second=0, microsecond=0)
            anterior = ultima.inicio.replace(second=0, microsecond=0) if ultima else None
            if anterior and momento - anterior < timedelta(hours=cada_horas):
                return NADA
            if not hay_leads_nuevos():
                return NADA  # sin leads nuevos desde la última carga: no se carga
            pedida = Actualizacion(origen=Actualizacion.Origen.AUTO, pedida=ahora)
        pedida.estado, pedida.inicio = Actualizacion.Estado.CORRIENDO, ahora
        pedida.progreso, pedida.etapa, pedida.progreso_actualizado = 0, "Preparando la PC", ahora
        pedida.save()
        avisar_telegram(f"🔄 Actualización #{pedida.pk} iniciada · 0% · {pedida.etapa}")
        self.stdout.write(str(pedida.pk))
        return 0

    def frecuencia(self, minutos):
        """Muestra (y si se pasa --minutos, cambia) cada cuánto sube la PC los leads.
        Imprime «minutos|inicio de la última carga ISO|próxima ISO» para el bot."""
        from sitio.models import FRECUENCIAS_CARGA

        conf, _ = Configuracion.objects.get_or_create(pk=1)
        if minutos is not None:
            if minutos not in dict(FRECUENCIAS_CARGA):
                raise CommandError(f"Frecuencia no válida: {minutos}")
            Configuracion.objects.filter(pk=1).update(actualizar_cada_min=minutos)
            conf.actualizar_cada_min = minutos
        ultima = (Actualizacion.objects.exclude(estado=Actualizacion.Estado.PEDIDA).exclude(inicio=None)
                  .order_by("-inicio").first())
        inicio = timezone.localtime(ultima.inicio) if ultima else None
        proxima = ""
        if conf.actualizar_cada_min and inicio:
            proxima = max(inicio + timedelta(minutes=conf.actualizar_cada_min), timezone.localtime()).isoformat()
        self.stdout.write(f"{conf.actualizar_cada_min}|{inicio.isoformat() if inicio else ''}|{proxima}")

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
        anterior = act.progreso
        act.progreso = max(anterior, porcentaje)
        act.etapa = o["etapa"][:120]
        act.progreso_actualizado = ahora
        act.save(update_fields=["progreso", "etapa", "progreso_actualizado"])
        if any(anterior < hito <= porcentaje for hito in HITOS):
            avisar_telegram(f"🔄 Actualización #{act.pk}: {act.progreso}% · {act.etapa}")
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
        error = o["estado"] == "error" or any(" ERROR" in x or "OMITIDA |" in x for x in lineas)
        if not error:
            from django.core.management import call_command
            from io import StringIO
            salida = StringIO()
            sinc_output = ""
            try:
                call_command("sincronizar_buzon", stdout=salida)
                sinc_output = salida.getvalue().strip()
                lineas.extend([l for l in sinc_output.splitlines() if l.strip() and not l.strip().startswith("PROGRESO|")])
                import json
                json_lines = [l for l in sinc_output.splitlines() if l.strip().startswith("{")]
                if json_lines:
                    try:
                        acuse = json.loads(json_lines[-1])
                        if not acuse.get("pendientes_despues"):
                            guardar_huella()
                        else:
                            lineas.append(f"Buzón: quedan {acuse['pendientes_despues']} pendientes para la próxima carga")
                    except (json.JSONDecodeError, IndexError, KeyError):
                        pass
            except Exception as exc:
                error = True
                lineas.append(f" ERROR buzón | {type(exc).__name__}; revisar acuses del consumidor")
        act.estado = Actualizacion.Estado.ERROR if error else Actualizacion.Estado.OK
        act.fin = timezone.now()
        act.progreso = 0 if error else 100
        act.etapa = "Con error" if error else "Lista"
        act.progreso_actualizado = act.fin
        act.resumen = resumir(lineas) or ("Terminó con error: mira el detalle" if error else "Sin cambios")
        act.detalle = "\n".join(lineas[-15:])[:4000]
        act.save()
        Configuracion.objects.filter(pk=1).update(pc_latido=act.fin)
        estado = "✅ Actualización lista" if act.estado == Actualizacion.Estado.OK else "⚠️ Actualización con error"
        avisar_telegram(f"{estado} #{act.pk}: {act.resumen or act.etapa}")
        self.stdout.write(act.resumen)
        if error:
            self.stdout.write("RESULTADO_ERROR: actualización registrada con error; consulta el detalle y los acuses")
