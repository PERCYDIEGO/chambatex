from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from directorio.models import Perfil

punto = [MinValueValidator(1), MaxValueValidator(5)]


class ResenaQuerySet(models.QuerySet):
    def publicadas(self):
        return self.filter(estado=Resena.Estado.PUBLICADA)


class Resena(models.Model):
    class Estado(models.TextChoices):
        PUBLICADA = "publicada", "Publicada"
        EN_REVISION = "revision", "En revisión (reportada)"
        OCULTA = "oculta", "Oculta por moderación"

    RELACIONES = {
        "taller": ["Trabajé ahí como maquinista", "Les mandé a confeccionar", "Les di un servicio"],
        "maquinista": ["Trabajó en mi taller", "Le di trabajo a destajo"],
        "proveedor": ["Contraté su servicio", "Les compré"],
        "tienda": ["Les compré", "Me atendieron un reclamo o garantía"],
    }

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="resenas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="resenas")
    relacion = models.CharField("cómo trabajaron", max_length=60)
    p1 = models.PositiveSmallIntegerField(validators=punto)
    p2 = models.PositiveSmallIntegerField(validators=punto)
    p3 = models.PositiveSmallIntegerField(validators=punto)
    p4 = models.PositiveSmallIntegerField(validators=punto)
    texto = models.TextField(max_length=1200)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PUBLICADA, db_index=True)
    con_trato = models.BooleanField("cerraron un trato en ChambaTex", default=False, db_default=False)
    propuesta = models.ForeignKey("chat.Propuesta", null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="resenas", verbose_name="trato que la verificó")
    respuesta = models.TextField("respuesta del dueño", max_length=800, blank=True)

    respuesta_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(default=timezone.now)
    editado = models.DateTimeField(null=True, blank=True)

    objects = ResenaQuerySet.as_manager()

    class Meta:
        verbose_name = "reseña"
        constraints = [models.UniqueConstraint(fields=["perfil", "autor"], name="una_resena_por_persona")]
        indexes = [models.Index(fields=["perfil", "estado", "-creado"])]

    def __str__(self):
        return f"{self.autor} → {self.perfil} ({self.promedio:.1f})"

    @property
    def puntos(self):
        return [self.p1, self.p2, self.p3, self.p4]

    @property
    def promedio(self):
        return sum(self.puntos) / 4

    @property
    def se_puede_deshacer(self):
        return timezone.now() - self.creado < timezone.timedelta(minutes=15)


class RecordatorioResena(models.Model):
    """Un trato cerrado espera la opinión de quien lo aceptó (hasta 2 avisos en el chat)."""
    propuesta = models.OneToOneField("chat.Propuesta", on_delete=models.CASCADE, related_name="recordatorio_resena")
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="recordatorios_resena")
    destinatario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recordatorios_resena")
    programado_para = models.DateTimeField(db_index=True)
    enviados = models.PositiveSmallIntegerField(default=0)
    ultimo_en = models.DateTimeField(null=True, blank=True)
    activo = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "recordatorio de reseña"
        verbose_name_plural = "recordatorios de reseñas"
        indexes = [models.Index(fields=["activo", "programado_para"], name="resenas_rec_programado")]

    def __str__(self):
        return f"{self.destinatario} → {self.perfil} ({self.enviados}/2)"


class Reporte(models.Model):
    MOTIVOS = [("falsa", "Es falsa o no trabajó con nosotros"), ("insulto", "Tiene insultos"),
               ("datos", "Publica datos personales"), ("otro", "Otro motivo")]
    resena = models.ForeignKey(Resena, on_delete=models.CASCADE, related_name="reportes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    motivo = models.CharField(max_length=10, choices=MOTIVOS)
    detalle = models.CharField(max_length=300, blank=True)
    resuelto = models.BooleanField(default=False)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "reporte de reseña"
        verbose_name_plural = "reportes de reseñas"
        constraints = [models.UniqueConstraint(fields=["resena", "usuario"], name="un_reporte_por_persona")]
