from django.conf import settings
from django.db import models
from django.utils import timezone

from sitio.imagenes import almacen_privado


class Conversacion(models.Model):
    class Tipo(models.TextChoices):
        DIRECTA = "directa", "Directa"
        GRUPO = "grupo", "Grupo"

    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.DIRECTA, db_index=True)
    titulo = models.CharField(max_length=120, blank=True)
    aviso = models.ForeignKey("avisos.Aviso", null=True, blank=True, on_delete=models.SET_NULL, related_name="conversaciones")
    perfil = models.ForeignKey("directorio.Perfil", null=True, blank=True, on_delete=models.SET_NULL, related_name="conversaciones")
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="conversaciones_creadas")
    activa = models.BooleanField(default=True)
    creado = models.DateTimeField(default=timezone.now)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizado", "-id"]
        indexes = [models.Index(fields=["tipo", "activa", "-actualizado"], name="chat_conv_tipo_act")]

    def __str__(self):
        return self.titulo or f"Conversación {self.pk}"

    def nombre_para(self, usuario):
        if self.tipo == self.Tipo.GRUPO:
            return self.titulo or "Grupo"
        otro = self.participantes.exclude(usuario=usuario).select_related("usuario").first()
        return otro.usuario.primer_nombre if otro else "Conversación"


class Participante(models.Model):
    class Rol(models.TextChoices):
        MIEMBRO = "miembro", "Miembro"
        ADMIN = "admin", "Admin"

    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="participantes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_participaciones")
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.MIEMBRO)
    ultimo_leido = models.DateTimeField(null=True, blank=True)
    silenciado = models.BooleanField(default=False)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversacion", "usuario"], name="chat_participante_unico")]
        indexes = [models.Index(fields=["usuario", "-creado"], name="chat_part_usuario")]

    def __str__(self):
        return f"{self.usuario_id} en {self.conversacion_id}"


class Mensaje(models.Model):
    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="mensajes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="chat_mensajes")
    texto = models.TextField(max_length=4000, blank=True)
    adjunto = models.FileField(upload_to="chat/%Y/%m/", blank=True, storage=almacen_privado)  # privado: solo lo abren los participantes
    adjunto_nombre = models.CharField(max_length=180, blank=True)
    creado = models.DateTimeField(default=timezone.now, db_index=True)
    editado = models.DateTimeField(null=True, blank=True)
    oculto = models.BooleanField(default=False)

    class Meta:
        ordering = ["creado", "id"]
        indexes = [models.Index(fields=["conversacion", "creado"], name="chat_msg_conv_fecha")]

    def __str__(self):
        return f"msg {self.pk} conv {self.conversacion_id}"

    @property
    def tiene_adjunto(self):
        return bool(self.adjunto)


class Bloqueo(models.Model):
    bloqueador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_bloqueos_hechos")
    bloqueado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_bloqueos_recibidos")
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bloqueador", "bloqueado"], name="chat_bloqueo_unico")]


class Reporte(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        REVISADO = "revisado", "Revisado"
        CERRADO = "cerrado", "Cerrado"

    reportante = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_reportes_hechos")
    mensaje = models.ForeignKey(Mensaje, null=True, blank=True, on_delete=models.SET_NULL, related_name="reportes")
    usuario_reportado = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="chat_reportes_recibidos")
    motivo = models.CharField(max_length=200)
    detalle = models.TextField(max_length=2000, blank=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-creado"]
