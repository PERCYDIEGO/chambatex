from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from directorio.models import Perfil, Zona
from sitio.imagenes import almacen_privado, limpiar


class Plan(models.Model):
    """Planes editables desde el panel: precio, cantidad de avisos y duración."""
    codigo = models.SlugField(max_length=30, unique=True)
    nombre = models.CharField(max_length=40)
    precio = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    avisos = models.PositiveIntegerField(null=True, blank=True, help_text="Vacío = sin límite. En el plan gratis: avisos activos a la vez")
    dias = models.PositiveIntegerField(null=True, blank=True, help_text="Días que dura el plan. Vacío = no vence")
    dias_aviso = models.PositiveIntegerField(default=15, help_text="Días que queda publicado cada aviso")
    dias_destacado = models.PositiveIntegerField(default=0, help_text="Días que la ficha sale destacada al activar el plan")
    periodo = models.CharField(max_length=20, blank=True, help_text="Texto junto al precio: «pago único», «al mes»")
    beneficios = models.TextField(help_text="Un beneficio por línea")
    con_estadisticas = models.BooleanField("con estadísticas de la ficha", default=False, db_default=False,
                                           help_text="El dueño ve el detalle: visitas y toques a WhatsApp por día y por aviso")
    recomendado = models.BooleanField(default=False)
    orden = models.PositiveSmallIntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["orden"]
        verbose_name = "plan"

    def __str__(self):
        return f"{self.nombre} (S/ {self.precio})"

    @property
    def gratis(self):
        return self.precio == 0

    @property
    def lista_beneficios(self):
        return [b.strip() for b in self.beneficios.splitlines() if b.strip()]


class Suscripcion(models.Model):
    """Lo que el usuario compró: avisos disponibles o tiempo ilimitado."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="suscripciones")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    avisos_restantes = models.PositiveIntegerField(null=True, blank=True, help_text="Vacío = sin límite")
    vence = models.DateTimeField(null=True, blank=True)
    es_prueba = models.BooleanField("prueba gratis", default=False, db_default=False)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "plan activo"
        verbose_name_plural = "planes activos"

    def __str__(self):
        return f"{self.usuario} · {self.plan.nombre}"

    @property
    def vigente(self):
        if self.vence and self.vence <= timezone.now():
            return False
        return self.avisos_restantes is None or self.avisos_restantes > 0


class Pago(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Por revisar"
        APROBADO = "aprobado", "Aprobado"
        RECHAZADO = "rechazado", "Rechazado"

    class Metodo(models.TextChoices):
        YAPE = "yape", "Yape"
        PLIN = "plin", "Plin"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pagos")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    monto = models.DecimalField(max_digits=7, decimal_places=2)
    metodo = models.CharField(max_length=5, choices=Metodo.choices, default=Metodo.YAPE)
    captura = models.ImageField(upload_to="pagos/%Y/%m/", storage=almacen_privado)
    numero_operacion = models.CharField(max_length=30, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    nota = models.CharField("nota para el usuario", max_length=200, blank=True)
    suscripcion = models.OneToOneField(Suscripcion, null=True, blank=True, on_delete=models.SET_NULL)
    revisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    revisado_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "pago por Yape/Plin"
        verbose_name_plural = "pagos por Yape/Plin"
        ordering = ["estado", "-creado"]

    def save(self, *args, **kwargs):
        creando = self.pk is None
        if self.captura and not self.captura.name.endswith(".webp"):
            self.captura = limpiar(self.captura, max_lado=2000)
        super().save(*args, **kwargs)
        if creando and self.estado == Pago.Estado.PENDIENTE:
            from .servicios import notificar_pago_pendiente
            notificar_pago_pendiente(self)


class Aviso(models.Model):
    class Tipo(models.TextChoices):
        PERSONAL = "personal", "Busco personal"
        TRABAJO = "trabajo", "Ofrezco mi trabajo"
        SERVICIO = "servicio", "Ofrezco un servicio"
        TALLER = "taller", "Busco taller para mi confección"

    class Estado(models.TextChoices):
        ACTIVO = "activo", "Activo"
        PAUSADO = "pausado", "Pausado"
        OCULTO = "oculto", "Oculto por moderación"

    TIPOS_POR_ROL = {
        "taller": [Tipo.PERSONAL, Tipo.TALLER, Tipo.SERVICIO],
        "maquinista": [Tipo.TRABAJO],
        "proveedor": [Tipo.SERVICIO],
        "tienda": [Tipo.SERVICIO, Tipo.PERSONAL],
        "marca": [Tipo.TALLER],
        "cliente": [Tipo.TALLER],
    }
    TIPOS_POR_FICHA = {
        "taller": [Tipo.PERSONAL, Tipo.TALLER, Tipo.SERVICIO],
        "maquinista": [Tipo.TRABAJO],
        "proveedor": [Tipo.SERVICIO],
        "tienda": [Tipo.SERVICIO, Tipo.PERSONAL],
        "marca": [Tipo.TALLER],
        "cliente": [Tipo.TALLER],
    }
    ICONOS = {Tipo.PERSONAL: "ph-users-three", Tipo.TRABAJO: "ph-hand-waving", Tipo.SERVICIO: "ph-wrench", Tipo.TALLER: "ph-storefront"}

    class Origen(models.TextChoices):
        REGISTRO = "registro", "Publicado en ChambaTex"
        IMPORTADO = "importado", "Anuncio público importado"

    # autor vacío = aviso importado de un anuncio público (Percy 19-11-2026: «se necesita costurero» = aviso)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="avisos")
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.REGISTRO, db_default="registro", db_index=True)
    origen_ref = models.CharField(max_length=64, blank=True, db_default="", db_index=True, help_text="Huella del anuncio importado")
    enlace = models.URLField("publicación original", max_length=300, blank=True, db_default="")
    foto = models.CharField("foto del anuncio", max_length=200, blank=True, db_default="", help_text="Ruta en media (anuncios/…)")
    perfil = models.ForeignKey(Perfil, null=True, blank=True, on_delete=models.SET_NULL, related_name="avisos")
    tipo = models.CharField(max_length=10, choices=Tipo.choices, db_index=True)
    titulo = models.CharField(max_length=90)
    detalle = models.TextField(max_length=1200)
    pago = models.CharField("pago o precio", max_length=60, blank=True)
    zona = models.ForeignKey(Zona, null=True, blank=True, on_delete=models.SET_NULL)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    suscripcion = models.ForeignKey(Suscripcion, null=True, blank=True, on_delete=models.SET_NULL, related_name="avisos",
                                    help_text="Vacío = aviso del plan gratis")
    creado = models.DateTimeField(default=timezone.now)
    vence = models.DateTimeField()

    class Meta:
        verbose_name = "aviso"
        ordering = ["-creado"]
        indexes = [models.Index(fields=["estado", "vence", "-creado"]), models.Index(fields=["tipo", "estado"])]

    def __str__(self):
        return self.titulo

    @property
    def icono(self):
        return self.ICONOS.get(self.tipo, "ph-megaphone")

    @property
    def vigente(self):
        return self.estado == self.Estado.ACTIVO and self.vence > timezone.now()

    @classmethod
    def vigentes(cls):
        # un aviso importado cuya ficha se borró no tiene a quién escribirle: no se muestra (council 19-11-2026)
        # Percy 25-11-2026: los avisos traídos del buscador (sin autor) solo salen 7 días desde que se publicaron
        from directorio.models import DIAS_RECIENTES
        return (cls.objects.filter(estado=cls.Estado.ACTIVO, vence__gt=timezone.now())
                .exclude(autor__isnull=True, perfil__isnull=True)
                .exclude(autor__isnull=True, creado__lt=timezone.now() - timedelta(days=DIAS_RECIENTES)))

    def save(self, *args, **kwargs):
        if not self.vence:
            self.vence = timezone.now() + timedelta(days=15)
        super().save(*args, **kwargs)


class PedidoVisto(models.Model):
    """Pedido de un cliente que busca taller, visto en un grupo de confección. Percy 25-11-2026: «serían todos los
    leads de clientes» y luego «los 3»: (1) enlace a su publicación, (2) su WhatsApp vía /contactar/ (exige cuenta,
    el número nunca va en el HTML, máx. MAX_TALLERES talleres por pedido para no llenarlo de mensajes) y (3) el
    equipo lo invita a publicar en ChambaTex. No se guarda su texto, nombre ni foto. Se borra a los 7 días."""
    MAX_TALLERES = 5

    ref = models.CharField(max_length=64, unique=True, help_text="Huella del anuncio")
    prendas = models.CharField(max_length=120, help_text="Separadas por coma, en minúscula: «polos, shorts»")
    cantidad = models.PositiveIntegerField(null=True, blank=True)
    zona = models.ForeignKey(Zona, null=True, blank=True, on_delete=models.SET_NULL)
    publicado = models.DateTimeField(db_index=True)
    enlace = models.URLField("publicación", max_length=300, blank=True, default="", db_default="")
    whatsapp = models.CharField(max_length=9, blank=True, default="", db_default="", help_text="Nunca se muestra")
    invitado = models.DateTimeField("invitado a ChambaTex", null=True, blank=True)
    oculto = models.BooleanField("quitado a pedido del cliente", default=False, db_default=False)

    class Meta:
        verbose_name = "pedido visto (resumen anónimo)"
        verbose_name_plural = "pedidos vistos (resúmenes anónimos)"
        ordering = ["-publicado"]

    def __str__(self):
        return f"{self.prendas} · {self.publicado:%d/%m}"

    @property
    def prenda_principal(self):
        return self.prendas.split(",")[0].strip()

    @property
    def lista_prendas(self):
        return [p.strip() for p in self.prendas.split(",") if p.strip()]

    @classmethod
    def recientes(cls):
        """Los de los últimos 7 días (misma regla que todo lo traído del buscador)."""
        from directorio.models import DIAS_RECIENTES
        return (cls.objects.filter(publicado__gte=timezone.now() - timedelta(days=DIAS_RECIENTES), oculto=False)
                .select_related("zona"))

    @property
    def contactable(self):
        return len(self.whatsapp) == 9

    @property
    def cupos_libres(self):
        return max(0, self.MAX_TALLERES - self.contactos.count())

    @classmethod
    def resumen(cls):
        """{"total": N, "prendas": [(prenda, n), …]} de la semana; se guarda 1 min en caché."""
        from collections import Counter
        from django.core.cache import cache

        def calcular():
            cuenta, total = Counter(), 0
            for prendas in cls.recientes().exclude(whatsapp="", enlace="").values_list("prendas", flat=True):  # solo los contactables
                total += 1
                cuenta.update({p.strip() for p in prendas.split(",") if p.strip()})
            return {"total": total, "prendas": cuenta.most_common(6)}
        return cache.get_or_set("pedidos_vistos:resumen", calcular, 60)  # 60 s: la carga corre desde la PC y no puede borrar la caché de la web


class PedidoContacto(models.Model):
    """Qué taller abrió el WhatsApp de qué pedido: limita a MAX_TALLERES por pedido y frena a quien recolecta."""
    pedido = models.ForeignKey(PedidoVisto, on_delete=models.CASCADE, related_name="contactos")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    creado = models.DateTimeField(default=timezone.now)
    gratis_sin_respuesta = models.BooleanField(default=False, db_default=False,
                                               help_text="Le escribió gratis porque nadie le había escrito en 48 h (no gasta su cupo)")

    class Meta:
        verbose_name = "contacto a un pedido"
        constraints = [models.UniqueConstraint(fields=["pedido", "usuario"], name="pedido_contacto_unico")]


class PedidoBloqueo(models.Model):
    """Cliente que pidió que no lo mostremos (derecho de oposición, Ley 29733). Vale para la PERSONA, no para un post:
    guarda solo la huella HMAC de su número (nunca el número) y no se borra con la limpieza de 7 días."""
    huella = models.CharField(max_length=64, unique=True)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "cliente que pidió no aparecer"
        verbose_name_plural = "clientes que pidieron no aparecer"

    @staticmethod
    def huella_de(celular):
        from directorio.management.commands.importar_hipertex import ref_privada
        return ref_privada("cliente-tel:" + celular)
