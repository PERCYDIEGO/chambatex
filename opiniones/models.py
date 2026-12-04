"""Opinión personalizada de quien se registró (Percy 03-12-2026: «feedback personalizado a las personas que se
registraron, algo sencillo»). Una pregunta según lo que hace, respuesta de un toque y comentario opcional."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Opinion(models.Model):
    class Respuesta(models.TextChoices):
        SI = "si", "😀 Sí"
        TODAVIA = "todavia", "😐 Todavía no"
        PROBLEMA = "problema", "😞 Tuve un problema"
        CERRADO = "cerrado", "Cerró sin responder"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="opiniones")
    rol = models.CharField(max_length=12, blank=True)
    pregunta = models.CharField(max_length=160, blank=True)
    respuesta = models.CharField(max_length=10, choices=Respuesta.choices, db_index=True)
    comentario = models.TextField("qué le falta o qué mejoraría", max_length=1000, blank=True)
    creado = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "opinión"
        verbose_name_plural = "opiniones"

    def __str__(self):
        return f"{self.usuario} · {self.get_respuesta_display()}"
