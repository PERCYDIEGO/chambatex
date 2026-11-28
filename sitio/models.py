import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.validators import RegexValidator
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone

celular_valido = RegexValidator(r"^9\d{8}$", "Escribe un celular de 9 dígitos que empiece con 9.")


class Configuracion(models.Model):
    """Datos del sitio que se editan desde el panel, nunca escritos a mano en el código."""
    nombre_sitio = models.CharField(max_length=60, default="ChambaTex")
    lema = models.CharField(max_length=140, default="La chamba textil, al toque")
    descripcion = models.CharField("Descripción para Google y WhatsApp", max_length=200,
                                   default="Talleres, maquinistas, servicios y tiendas textiles de Gamarra y Lima, "
                                           "con reseñas, avisos de chamba y precios. Gratis.")
    yape_numero = models.CharField("Celular de Yape", max_length=9, blank=True, validators=[celular_valido])
    plin_numero = models.CharField("Celular de Plin", max_length=9, blank=True, validators=[celular_valido])
    pago_titular = models.CharField("Titular que aparece al yapear", max_length=80, blank=True)
    yape_qr = models.ImageField("QR de Yape", upload_to="sitio/", blank=True)
    whatsapp_soporte = models.CharField("WhatsApp de atención", max_length=9, blank=True, validators=[celular_valido])
    horario_activacion = models.CharField(max_length=80, default="8 a. m. a 8 p. m.")
    horas_activacion = models.PositiveSmallIntegerField(default=2)
    dias_prueba = models.PositiveSmallIntegerField("días de prueba gratis", default=7, db_default=7,
                                                   help_text="Prueba del plan completo al completar la ficha (foto o descripción). 0 = sin prueba")
    correo_contacto = models.EmailField(blank=True)
    responsable_nombre = models.CharField("Nombre o razón social del responsable", max_length=120, blank=True)
    responsable_ruc = models.CharField("RUC del responsable", max_length=11, blank=True)
    responsable_domicilio = models.CharField("Domicilio legal del responsable", max_length=200, blank=True)
    responsable_correo = models.EmailField("Correo del responsable", blank=True)
    # Percy 24-11-2026: la PC que trae los leads del buscador avisa que está prendida cada 10 min (se escribe con
    # .update(), nunca con save(), para no pisar lo que el equipo edite aquí al mismo tiempo)
    pc_latido = models.DateTimeField("la PC respondió por última vez", null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "configuración"
        verbose_name_plural = "configuración"

    def __str__(self):
        return "Configuración del sitio"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete("sitio:config")

    @classmethod
    def actual(cls) -> "Configuracion":
        conf = cache.get("sitio:config")
        if conf is None:
            conf, _ = cls.objects.get_or_create(pk=1)
            cache.set("sitio:config", conf, 300)
        return conf


class SolicitudDatos(models.Model):
    class Tipo(models.TextChoices):
        ACCESO = "acceso", "Acceso a mis datos"
        RECTIFICACION = "rectificacion", "Rectificación"
        CANCELACION = "cancelacion", "Cancelación"
        OPOSICION = "oposicion", "Oposición"

    tipo = models.CharField("qué quieres hacer", max_length=20, choices=Tipo.choices)
    nombre = models.CharField("tu nombre", max_length=80)
    celular = models.CharField("celular", max_length=9, blank=True, validators=[celular_valido])
    correo = models.EmailField("correo para responderte", blank=True)
    detalle = models.TextField("detalle", max_length=1000)
    creado = models.DateTimeField(default=timezone.now)
    atendido = models.BooleanField("atendido", default=False)
    respuesta = models.TextField("respuesta del equipo", blank=True)

    class Meta:
        verbose_name = "solicitud de datos"
        verbose_name_plural = "solicitudes de datos"
        ordering = ["-creado"]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.nombre}"


class Actualizacion(models.Model):
    """Percy 24-11-2026: cada carga de leads del buscador de Hipertex a la web. El admin pide una con el botón
    «Actualizar ahora» (queda «pedida»); la PC la toma en su próxima vuelta (cada 10 min) y anota el resultado.
    Sin pedido, la PC actualiza sola cada 3 horas."""
    class Estado(models.TextChoices):
        PEDIDA = "pedida", "Pedida: la PC la toma en unos minutos"
        CORRIENDO = "corriendo", "Actualizando…"
        OK = "ok", "Lista"
        ERROR = "error", "Con error"

    class Origen(models.TextChoices):
        AUTO = "auto", "Automática"
        BOTON = "boton", "Botón del admin"

    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PEDIDA, db_index=True)
    origen = models.CharField(max_length=6, choices=Origen.choices, default=Origen.BOTON)
    pedida_por = models.ForeignKey("cuentas.Usuario", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    pedida = models.DateTimeField(default=timezone.now)
    inicio = models.DateTimeField(null=True, blank=True)
    fin = models.DateTimeField(null=True, blank=True)
    resumen = models.CharField(max_length=300, blank=True)
    detalle = models.TextField(blank=True, max_length=4000, help_text="Últimas líneas del registro de la PC (sin celulares)")
    progreso = models.PositiveSmallIntegerField(default=0, editable=False)
    etapa = models.CharField(max_length=120, blank=True, editable=False)
    progreso_actualizado = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "actualización de leads"
        verbose_name_plural = "actualizaciones de leads"
        ordering = ["-pedida"]

    def __str__(self):
        return f"{self.get_origen_display()} {self.pedida:%d/%m %H:%M} · {self.get_estado_display()}"

    @property
    def duracion(self):
        if self.inicio and self.fin:
            m = int((self.fin - self.inicio).total_seconds() // 60)
            return f"{m} min" if m else "menos de 1 min"
        return ""


class Beneficio(models.Model):
    """Percy 27-11-2026: créditos reales de bienvenida y referidos. Nunca inventa clientes: solo permite
    usar leads existentes y guarda cuántos se gastaron."""

    class Tipo(models.TextChoices):
        CONTACTOS = "contactos", "Clientes o consultas"
        POSTULACIONES = "postulaciones", "Postulaciones destacadas"
        AVISOS = "avisos", "Avisos extra"
        DESTACADO = "destacado", "Días destacado"

    class Origen(models.TextChoices):
        BIENVENIDA = "bienvenida", "Bienvenida"
        REFERIDO = "referido", "Referido"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="beneficios")
    tipo = models.CharField(max_length=16, choices=Tipo.choices, db_index=True)
    cantidad = models.PositiveSmallIntegerField()
    usados = models.PositiveSmallIntegerField(default=0)
    creado = models.DateTimeField(default=timezone.now)
    vence = models.DateTimeField()
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.BIENVENIDA)
    invitador = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="beneficios_entregados")

    class Meta:
        verbose_name = "beneficio de bienvenida o referido"
        verbose_name_plural = "beneficios de bienvenida y referidos"
        constraints = [models.UniqueConstraint(fields=["usuario", "tipo", "origen", "invitador"],
                                               name="beneficio_unico_por_origen")]
        indexes = [models.Index(fields=["usuario", "tipo", "vence"])]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.restantes}/{self.cantidad} · {self.usuario}"

    @property
    def restantes(self):
        return max(0, self.cantidad - self.usados)

    @property
    def vigente(self):
        return self.vence > timezone.now() and self.restantes > 0

    @classmethod
    def otorgar(cls, usuario, tipo, cantidad, dias=30, origen=Origen.BIENVENIDA, invitador=None):
        if not usuario or not getattr(usuario, "is_authenticated", False) or usuario.is_staff or usuario.is_superuser:
            return None
        if invitador_id := getattr(invitador, "pk", None):
            if invitador_id == usuario.pk:
                return None
        ahora = timezone.now()
        from datetime import timedelta
        _, creado = cls.objects.get_or_create(
            usuario=usuario, tipo=tipo, origen=origen, invitador=invitador,
            defaults={"cantidad": cantidad, "vence": ahora + timedelta(days=dias)})
        return creado

    @classmethod
    def disponibles(cls, usuario, tipo):
        if not usuario or not getattr(usuario, "is_authenticated", False):
            return 0
        return sum(b.restantes for b in cls.objects.filter(
            usuario=usuario, tipo=tipo, vence__gt=timezone.now(), usados__lt=F("cantidad")))

    @classmethod
    @transaction.atomic
    def consumir(cls, usuario, tipo):
        if not usuario or not getattr(usuario, "is_authenticated", False):
            return None
        cls.usuario.field.model.objects.select_for_update().filter(pk=usuario.pk).first()  # un solo gasto a la vez
        beneficio = (cls.objects.select_for_update()
                     .filter(usuario=usuario, tipo=tipo, vence__gt=timezone.now(), usados__lt=F("cantidad"))
                     .order_by("vence", "pk").first())
        if beneficio is None:
            return None
        beneficio.usados += 1
        beneficio.save(update_fields=["usados"])
        return beneficio

    @classmethod
    def resumen(cls, usuario):
        return list(cls.objects.filter(usuario=usuario, vence__gt=timezone.now()).order_by("tipo", "vence"))


class Invitacion(models.Model):
    """Código que el invitador comparte. Se marca cuando el invitado confirma su celular."""

    codigo = models.CharField(max_length=10, unique=True)
    invitador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="invitaciones")
    creado = models.DateTimeField(default=timezone.now)
    usado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="invitacion_usada")
    usado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "invitación de referido"
        verbose_name_plural = "invitaciones de referido"

    def __str__(self):
        return f"{self.codigo} · {self.invitador}"

    @classmethod
    def crear(cls, usuario):
        for _ in range(8):
            codigo = "CT" + secrets.token_hex(3).upper()
            if not cls.objects.filter(codigo=codigo).exists():
                return cls.objects.create(codigo=codigo, invitador=usuario)
        return cls.objects.filter(invitador=usuario, usado_por__isnull=True).first()

    @classmethod
    def valida(cls, codigo):
        if not codigo:
            return None
        # Claude 27-11-2026: el enlace se comparte en grupos; sirve para TODOS los invitados, no solo para el primero
        return cls.objects.filter(codigo=str(codigo).strip().upper()).first()
