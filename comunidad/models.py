from statistics import quantiles

from django.conf import settings
from django.db import models
from django.utils import timezone

from directorio.models import Prenda


def rango_precios(precios):
    """Rango de precios: cuartiles si hay 4 o más, si no mínimo y máximo. None con menos de 2."""
    precios = sorted(float(p) for p in precios)
    if len(precios) < 2:
        return None
    if len(precios) >= 4:
        q = quantiles(precios, n=4)
        return {"desde": q[0], "hasta": q[2], "n": len(precios)}
    return {"desde": precios[0], "hasta": precios[-1], "n": len(precios)}


class Post(models.Model):
    class Tipo(models.TextChoices):
        PREGUNTA = "pregunta", "Pregunta"
        RECOMENDACION = "recomendacion", "Recomendación"
        COTIZACION = "cotizacion", "Cotización"
        ALERTA = "alerta", "Alerta"

    class Estado(models.TextChoices):
        PUBLICADO = "publicado", "Publicado"
        OCULTO = "oculto", "Oculto por moderación"

    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts")
    tipo = models.CharField(max_length=14, choices=Tipo.choices, db_index=True)
    titulo = models.CharField(max_length=140)
    cuerpo = models.TextField(max_length=2000, blank=True)
    anonimo = models.BooleanField("publicar sin mi nombre", default=False)
    prenda = models.ForeignKey(Prenda, null=True, blank=True, on_delete=models.SET_NULL)
    cantidad = models.PositiveIntegerField(null=True, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PUBLICADO, db_index=True)
    votos = models.PositiveIntegerField(default=0)
    num_respuestas = models.PositiveIntegerField(default=0)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "publicación"
        verbose_name_plural = "publicaciones"
        ordering = ["-creado"]
        indexes = [models.Index(fields=["estado", "-creado"]), models.Index(fields=["estado", "-votos"])]

    def __str__(self):
        return self.titulo

    @property
    def nombre_autor(self):
        return "Anónimo" if self.anonimo else self.autor.nombre

    def precio_referencia(self):
        """Rango de precios que dio la comunidad: cuartiles si hay 4 o más, si no mínimo y máximo."""
        return rango_precios(self.respuestas.filter(estado="publicado", precio_unitario__isnull=False)
                             .values_list("precio_unitario", flat=True))


class Respuesta(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="respuestas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    texto = models.TextField(max_length=1500)
    precio_unitario = models.DecimalField("precio por prenda (S/)", max_digits=8, decimal_places=2, null=True, blank=True)
    estado = models.CharField(max_length=10, choices=Post.Estado.choices, default=Post.Estado.PUBLICADO)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["creado"]
        verbose_name = "respuesta"


class Voto(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="lista_votos")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "usuario"], name="un_voto_por_persona")]
