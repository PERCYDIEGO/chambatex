from django.conf import settings
from django.db import models
from django.utils.text import slugify


class PrendaArmado(models.Model):
    """Prenda que se puede armar: vincula catálogo ChambaTex + receta de armado."""
    prenda_catalogo = models.OneToOneField('directorio.Prenda', on_delete=models.PROTECT, related_name='armado',
                                           null=True, blank=True)
    # Nombre propio de la prenda de armado (p. ej. «Pantalón chino»); si está vacío se usa el del catálogo.
    nombre = models.CharField(max_length=80, blank=True)
    SILUETAS = [('superior', 'Prenda superior'), ('pantalon', 'Pantalón'), ('short', 'Short'),
                ('falda', 'Falda'), ('vestido', 'Vestido')]
    silueta = models.CharField("dibujo", max_length=12, choices=SILUETAS, blank=True,
                               help_text="Forma del dibujo numerado en la ficha.")
    codigo = models.SlugField(unique=True)              # "polo-basico", "casaca-bomber"
    icono = models.CharField(max_length=50, default="t-shirt")  # Phosphor icon
    imagen = models.ImageField("foto de prenda", upload_to="armado/fotos/", blank=True,
                               help_text="Foto de la prenda lista para publicar en fichas. JPG/PNG/WebP.")
    descripcion = models.TextField(blank=True)
    orden = models.PositiveIntegerField(default=0)
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['orden', 'prenda_catalogo__nombre']
        verbose_name = "prenda para armado"
        verbose_name_plural = "prendas para armado"

    def __str__(self):
        return self.nombre_mostrar

    @property
    def nombre_mostrar(self):
        if self.nombre:
            return self.nombre
        return self.prenda_catalogo.nombre if self.prenda_catalogo_id else self.codigo

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = slugify(self.nombre_mostrar)[:50]
        super().save(*args, **kwargs)


class OperacionArmado(models.Model):
    """Cada paso del armado en orden secuencial (1, 2, 3...)."""
    class Grupo(models.TextChoices):
        PREPARACION = "preparacion", "Preparación"
        CORTE = "corte", "Corte"
        COSTURA = "costura", "Costura"
        ARMADO = "armado", "Armado/Ensamblaje"
        CUELLO = "cuello", "Cuello y tapetas"
        MANGAS = "mangas", "Mangas y puños"
        CIERRES = "cierres", "Cierres y remates"
        ACABADOS = "acabados", "Acabados finales"
        CONTROL = "control", "Control calidad"
        EMPAQUE = "empaque", "Empaque y etiquetado"
        PERSONALIZADA = "personalizada", "Personalizada"

    prenda = models.ForeignKey(PrendaArmado, on_delete=models.CASCADE, related_name='operaciones')
    nombre = models.CharField(max_length=100)
    codigo = models.SlugField(max_length=60)
    descripcion = models.TextField(blank=True)
    orden = models.PositiveIntegerField()               # Secuencia: 1, 2, 3...
    grupo = models.CharField(max_length=20, choices=Grupo.choices, default=Grupo.COSTURA)
    icono = models.CharField(max_length=50, blank=True)  # Phosphor icon name
    # Referencia a servicio del catálogo ChambaTex (opcional)
    servicio_ref = models.ForeignKey('directorio.Servicio', null=True, blank=True, on_delete=models.SET_NULL)
    # Maquinaria típica (para filtrar talleres que la tienen)
    maquina_requerida = models.ForeignKey('directorio.TipoMaquina', null=True, blank=True, on_delete=models.SET_NULL)
    # Veces por prenda (default, editable en UI)
    veces_default = models.PositiveSmallIntegerField(default=1)
    # Unidad de medida
    UNIDAD_CHOICES = [
        ('prenda', 'Por prenda'),
        ('par', 'Par'),
        ('metro', 'Metro lineal'),
        ('unidad', 'Unidad'),
    ]
    unidad = models.CharField(max_length=10, choices=UNIDAD_CHOICES, default='prenda')
    activa = models.BooleanField(default=True)
    es_obligatoria = models.BooleanField(default=True)  # Si false, es opcional
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['prenda', 'orden', 'nombre']
        unique_together = [['prenda', 'codigo']]
        verbose_name = "operación de armado"
        verbose_name_plural = "operaciones de armado"

    def __str__(self):
        return f"{self.prenda} · {self.orden:02d} · {self.nombre}"


class CostoOperacion(models.Model):
    """Costo/valor por operación. Fuente: global (referencia mercado), taller, o usuario."""
    class Fuente(models.TextChoices):
        GLOBAL = "global", "Referencia mercado Perú"
        TALLER = "taller", "Personalizado por taller"
        USUARIO = "usuario", "Personalizado por usuario"

    operacion = models.OneToOneField(OperacionArmado, on_delete=models.CASCADE, related_name='costo')
    valor = models.DecimalField(max_digits=10, decimal_places=2, help_text="En soles (PEN)")
    moneda = models.CharField(max_length=3, default="PEN")
    fuente = models.CharField(max_length=10, choices=Fuente.choices, default=Fuente.GLOBAL)
    taller = models.ForeignKey('directorio.Perfil', null=True, blank=True, on_delete=models.CASCADE, limit_choices_to={'tipo': 'taller'})
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE)
    actualizada = models.DateTimeField(auto_now=True)
    notas = models.TextField(blank=True, help_text="Fuente del precio, observaciones")

    class Meta:
        verbose_name = "costo de operación"
        verbose_name_plural = "costos de operaciones"

    def __str__(self):
        return f"{self.operacion} · S/ {self.valor} ({self.get_fuente_display()})"


class RecetaPrenda(models.Model):
    """Receta completa: qué operaciones lleva cada prenda y en qué orden/cantidad."""
    prenda = models.OneToOneField(PrendaArmado, on_delete=models.CASCADE, related_name='receta')
    # Operaciones base (de la lista operaciones)
    operaciones = models.ManyToManyField(OperacionArmado, through='RecetaOperacion', related_name='recetas')
    # Totales precalculados (para rendimiento)
    total_operaciones = models.PositiveSmallIntegerField(default=0)
    costo_referencia_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    # De dónde salen los precios por operación (tarifario de taller, desglose publicado, estimado)
    fuente = models.CharField(max_length=200, blank=True)
    fuente_url = models.URLField(blank=True)
    tipo_fuente = models.CharField(max_length=40, blank=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "receta de prenda"
        verbose_name_plural = "recetas de prendas"

    def __str__(self):
        return f"Receta: {self.prenda}"


class RecetaOperacion(models.Model):
    """Detalle de cada operación en la receta: veces, orden, notas."""
    receta = models.ForeignKey(RecetaPrenda, on_delete=models.CASCADE)
    operacion = models.ForeignKey(OperacionArmado, on_delete=models.CASCADE)
    veces = models.PositiveSmallIntegerField(default=1)
    orden = models.PositiveIntegerField()  # Orden dentro de la receta
    notas = models.CharField(max_length=200, blank=True)
    es_opcional = models.BooleanField(default=False)
    # Tarifario: precio de taller de esta operación en ESTA prenda (manda sobre el costo global de la operación)
    precio = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    maquina = models.CharField(max_length=80, blank=True)
    minutos = models.DecimalField("minutos estándar", max_digits=6, decimal_places=2, null=True, blank=True)
    zona = models.CharField(max_length=30, blank=True, help_text="Dónde va el número en el dibujo (hombreado, basta, pretina…)")

    class Meta:
        ordering = ['receta', 'orden']
        unique_together = [['receta', 'operacion']]

class ComentarioArmado(models.Model):
    """Comentario público sobre el armado y los precios de una prenda (solo con cuenta)."""
    class Estado(models.TextChoices):
        PUBLICADO = "publicado", "Publicado"
        OCULTO = "oculto", "Oculto por moderación"

    prenda = models.ForeignKey(PrendaArmado, on_delete=models.CASCADE, related_name='comentarios')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comentarios_armado')
    texto = models.TextField(max_length=600)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PUBLICADO, db_index=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado']
        verbose_name = "comentario de armado"
        verbose_name_plural = "comentarios de armado"

    def __str__(self):
        return f"{self.prenda} · {self.texto[:40]}"


class ReaccionArmado(models.Model):
    """¿El precio de taller de esta prenda es justo, bajo o alto? Una reacción por usuario y prenda."""
    class Tipo(models.TextChoices):
        JUSTO = "justo", "Precio justo"
        BAJO = "bajo", "Muy bajo"
        ALTO = "alto", "Muy alto"

    prenda = models.ForeignKey(PrendaArmado, on_delete=models.CASCADE, related_name='reacciones')
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reacciones_armado')
    tipo = models.CharField(max_length=6, choices=Tipo.choices)
    # Percy 09-12-2026: «¿Cuánto cobras tú?» (opcional, solo quien cose): con varios, el rango sale de estos precios
    precio_propio = models.DecimalField("cuánto cobra él por prenda", max_digits=7, decimal_places=2, null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['prenda', 'usuario'], name='armado_reaccion_una_por_usuario')]
        verbose_name = "reacción al precio"
        verbose_name_plural = "reacciones al precio"

    def __str__(self):
        return f"{self.prenda} · {self.get_tipo_display()}"
