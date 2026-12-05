from django.conf import settings
from django.db import models
from django.utils.text import slugify


class PrendaArmado(models.Model):
    """Prenda que se puede armar: vincula catálogo ChambaTex + receta de armado."""
    prenda_catalogo = models.OneToOneField('directorio.Prenda', on_delete=models.PROTECT, related_name='armado')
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
        return self.prenda_catalogo.nombre

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = slugify(self.prenda_catalogo.nombre)[:50]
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

    class Meta:
        ordering = ['receta', 'orden']
        unique_together = [['receta', 'operacion']]