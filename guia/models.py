"""Información pública del rubro textil: precios de referencia y guías/normativa/ferias.
Todo se edita desde el panel de administración; nada queda escrito en el código."""
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from directorio.models import Prenda, Servicio


class Origen(models.TextChoices):
    EQUIPO = "equipo", "Equipo de ChambaTex"
    DEMO = "demo", "Dato de ejemplo"


class PrecioReferencia(models.Model):
    class Categoria(models.TextChoices):
        CONFECCION = "confeccion", "Confección por prenda"
        SERVICIO = "servicio", "Servicios"
        MANO_OBRA = "mano_obra", "Pago a maquinistas"
        INSUMO = "insumo", "Telas e insumos"

    ICONOS = {"confeccion": "ph-t-shirt", "servicio": "ph-wrench", "mano_obra": "ph-user", "insumo": "ph-package"}

    categoria = models.CharField(max_length=12, choices=Categoria.choices, db_index=True)
    concepto = models.CharField(max_length=90, help_text="Ej.: Polo cuello redondo, Bordado de logo pequeño")
    prenda = models.ForeignKey(Prenda, null=True, blank=True, on_delete=models.SET_NULL)
    servicio = models.ForeignKey(Servicio, null=True, blank=True, on_delete=models.SET_NULL)
    unidad = models.CharField(max_length=30, default="por prenda", help_text="por prenda, por docena, por semana, por metro…")
    desde = models.DecimalField("desde (S/)", max_digits=8, decimal_places=2)
    hasta = models.DecimalField("hasta (S/)", max_digits=8, decimal_places=2)
    condicion = models.CharField(max_length=80, blank=True, help_text="Ej.: pedidos de 300 a más, solo mano de obra")
    nota = models.CharField(max_length=200, blank=True)
    origen = models.CharField(max_length=8, choices=Origen.choices, default=Origen.EQUIPO)
    actualizado = models.DateField(default=timezone.localdate)
    orden = models.PositiveSmallIntegerField(default=100)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "precio de referencia"
        verbose_name_plural = "precios de referencia"
        ordering = ["categoria", "orden", "concepto"]

    def __str__(self):
        return f"{self.concepto} ({self.unidad})"

    @property
    def icono(self):
        return self.ICONOS.get(self.categoria, "ph-tag")


class Articulo(models.Model):
    class Categoria(models.TextChoices):
        GUIA = "guia", "Guías"
        NORMATIVA = "normativa", "Trámites y normas"
        FERIA = "feria", "Ferias y eventos"
        NOTICIA = "noticia", "Noticias"

    ICONOS = {"guia": "ph-book-open-text", "normativa": "ph-scales", "feria": "ph-calendar-star", "noticia": "ph-newspaper"}

    categoria = models.CharField(max_length=10, choices=Categoria.choices, db_index=True)
    titulo = models.CharField(max_length=120)
    slug = models.SlugField(max_length=130, unique=True, blank=True)
    resumen = models.CharField(max_length=220, help_text="Se ve en las tarjetas y en Google")
    cuerpo = models.TextField(help_text="Párrafos separados por una línea en blanco. «## » para subtítulos, «- » para listas.")
    fecha_evento = models.DateField(null=True, blank=True, help_text="Solo ferias y eventos")
    fecha_fin = models.DateField(null=True, blank=True)
    lugar = models.CharField(max_length=120, blank=True)
    enlace = models.URLField("enlace oficial", blank=True)
    destacado = models.BooleanField(default=False)
    publicado = models.BooleanField(default=True)
    origen = models.CharField(max_length=8, choices=Origen.choices, default=Origen.EQUIPO)
    creado = models.DateTimeField(default=timezone.now)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "artículo"
        ordering = ["-destacado", "-creado"]

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titulo)[:120] or "articulo"
            slug, n = base, 2
            while Articulo.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("guia:articulo", args=[self.slug])

    @property
    def icono(self):
        return self.ICONOS.get(self.categoria, "ph-article")

    @property
    def proximo(self):
        fin = self.fecha_fin or self.fecha_evento
        return bool(fin and fin >= timezone.localdate())
