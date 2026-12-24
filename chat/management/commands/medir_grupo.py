import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Exists, OuterRef, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from avisos.models import Aviso, Pago
from chat.grupo import LIMA
from chat.models import Conversacion, Mensaje
from chat.moderador import tiene_celular


class Command(BaseCommand):
    help = "Mide la actividad del grupo y escribe un resumen JSON."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=30)

    def handle(self, *args, dias, **options):
        if dias < 1:
            raise CommandError("Indica al menos un día.")
        desde = timezone.now() - timedelta(days=dias)
        grupo = Conversacion.objects.filter(tipo=Conversacion.Tipo.GRUPO, activa=True).order_by("pk").first()
        todos = grupo.mensajes.all() if grupo else Mensaje.objects.none()
        mensajes = todos.filter(creado__gte=desde)
        autores = (mensajes.filter(tipo__in=[Mensaje.Tipo.TEXTO, Mensaje.Tipo.PREGUNTA], autor__isnull=False)
                   .order_by().values("autor_id").annotate(dias=Count(TruncDate("creado", tzinfo=LIMA), distinct=True)))
        ids = list(autores.values_list("autor_id", "dias"))
        personas = [pk for pk, _ in ids]
        preguntas = mensajes.filter(tipo__in=[Mensaje.Tipo.PREGUNTA, Mensaje.Tipo.SISTEMA])
        respuestas = todos.filter(
            responde_a=OuterRef("pk"), autor__isnull=False, oculto=False,
            creado__gt=OuterRef("creado"), creado__lte=OuterRef("creado") + timedelta(hours=24),
        ).exclude(autor_id=OuterRef("autor_id"))
        totales = preguntas.aggregate(total=Count("pk"), respondidas=Count("pk", filter=Q(Exists(respuestas))))
        privadas = Mensaje.objects.filter(
            conversacion__tipo=Conversacion.Tipo.DIRECTA, tipo=Mensaje.Tipo.TEXTO, creado__gte=desde,
        ).values_list("texto", flat=True)
        resumen = {
            "dias": dias,
            "mensajes": mensajes.count(),
            "personas": len(personas),
            "personas_en_dos_dias": sum(n >= 2 for _, n in ids),
            "preguntas": totales["total"],
            "porcentaje_respondidas_en_24h": round(100 * totales["respondidas"] / totales["total"], 2) if totales["total"] else 0,
            "avisos_desde_grupo": Aviso.objects.filter(desde_grupo=True, creado__gte=desde).count(),
            "pagos_aprobados": Pago.objects.filter(usuario_id__in=personas, estado=Pago.Estado.APROBADO,
                                                  revisado_en__gte=desde).count(),
            "chats_directos_nuevos": Conversacion.objects.filter(tipo=Conversacion.Tipo.DIRECTA, creado__gte=desde,
                                                               creado_por_id__in=personas).count(),
            "mensajes_privados_con_celular": sum(tiene_celular(texto) for texto in privadas.iterator()),
        }
        self.stdout.write(json.dumps(resumen, ensure_ascii=False))
