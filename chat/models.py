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
    publico = models.BooleanField(default=False, db_default=False)
    preguntas = models.TextField(blank=True, db_default="")
    pregunta_fecha = models.DateField(null=True, blank=True, db_default=None)
    pregunta_n = models.PositiveIntegerField(default=0, db_default=0)
    ia_mes = models.CharField(max_length=7, blank=True, db_default="")
    ia_usos = models.PositiveIntegerField(default=0, db_default=0)

    class Meta:
        ordering = ["-actualizado", "-id"]
        indexes = [models.Index(fields=["tipo", "activa", "-actualizado"], name="chat_conv_tipo_act")]

    def __str__(self):
        return self.titulo or f"Conversación {self.pk}"

    def nombre_para(self, usuario):
        if self.tipo == self.Tipo.GRUPO:
            return self.titulo or "Grupo"
        otro = next((p for p in self.participantes.all() if p.usuario_id != usuario.pk), None)
        from .servicios import nombre_de
        return nombre_de(otro.usuario) if otro else "Conversación"


class Participante(models.Model):
    class Rol(models.TextChoices):
        MIEMBRO = "miembro", "Miembro"
        ADMIN = "admin", "Admin"

    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="participantes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_participaciones")
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.MIEMBRO)
    ultimo_leido = models.DateTimeField(null=True, blank=True)
    eliminado_hasta = models.DateTimeField(null=True, blank=True, db_default=None,
                                           help_text="Eliminó el chat solo para sí: no ve los mensajes hasta esta fecha")
    silenciado = models.BooleanField(default=False)
    comparte_whatsapp = models.BooleanField(default=False, db_default=False,
                                            help_text="Aceptó mostrar su WhatsApp en esta conversación (se abre solo si los dos aceptan)")
    faltas = models.PositiveSmallIntegerField(default=0, db_default=0)
    falta_en = models.DateTimeField(null=True, blank=True, db_default=None)
    silenciado_hasta = models.DateTimeField(null=True, blank=True, db_default=None)
    expulsado = models.BooleanField(default=False, db_default=False)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversacion", "usuario"], name="chat_participante_unico")]
        indexes = [models.Index(fields=["usuario", "-creado"], name="chat_part_usuario")]

    def __str__(self):
        return f"{self.usuario_id} en {self.conversacion_id}"


class Propuesta(models.Model):
    """Percy 25-11-2026 (chat Fase B): propuesta con precio y fecha para cerrar el trato dentro del chat.
    Aceptada = «trato cerrado» (sale en Mis tratos y marca la reseña como «con trato»). El pago va fuera de ChambaTex."""
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Esperando respuesta"
        ACEPTADA = "aceptada", "Trato cerrado"
        CAMBIO = "cambio", "Pidió cambios"
        RECHAZADA = "rechazada", "No aceptada"
        RETIRADA = "retirada", "Reemplazada"

    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="propuestas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="chat_propuestas")
    que = models.CharField("qué se hará o venderá", max_length=120)
    cantidad = models.PositiveIntegerField(null=True, blank=True)
    precio_unitario = models.DecimalField("precio por unidad (S/)", max_digits=9, decimal_places=2, null=True, blank=True)
    total = models.DecimalField("total (S/)", max_digits=11, decimal_places=2, null=True, blank=True)
    fecha_entrega = models.DateField("entrega", null=True, blank=True)
    adelanto = models.DecimalField("adelanto (S/)", max_digits=11, decimal_places=2, null=True, blank=True)
    nota = models.CharField(max_length=300, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    respondida_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    respondida = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-creado", "-id"]
        constraints = [models.UniqueConstraint(fields=["conversacion"], condition=models.Q(estado="pendiente"),
                                               name="chat_prop_una_pendiente")]

    def __str__(self):
        return f"{self.que} ({self.get_estado_display()})"

    @property
    def cerrada(self):
        return self.estado != self.Estado.PENDIENTE


class Mensaje(models.Model):
    class Tipo(models.TextChoices):
        TEXTO = "texto", "Mensaje"
        PROPUESTA = "propuesta", "Propuesta"
        SISTEMA = "sistema", "Aviso del chat"
        AVISO = "aviso", "Aviso"
        PREGUNTA = "pregunta", "Pregunta"

    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="mensajes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="chat_mensajes")
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.TEXTO, db_default="texto")
    propuesta = models.ForeignKey(Propuesta, null=True, blank=True, on_delete=models.SET_NULL, related_name="mensajes")
    aviso = models.ForeignKey("avisos.Aviso", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensajes_grupo")
    post = models.ForeignKey("comunidad.Post", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensajes_grupo")
    respuesta = models.OneToOneField("comunidad.Respuesta", null=True, blank=True, db_default=None, on_delete=models.CASCADE, related_name="mensaje_grupo")
    responde_a = models.ForeignKey("self", null=True, blank=True, db_default=None, on_delete=models.SET_NULL, related_name="contestaciones")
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
