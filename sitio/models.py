from django.core.cache import cache
from django.core.validators import RegexValidator
from django.db import models

celular_valido = RegexValidator(r"^9\d{8}$", "Escribe un celular de 9 dígitos que empiece con 9.")


class Configuracion(models.Model):
    """Datos del sitio que se editan desde el panel, nunca escritos a mano en el código."""
    nombre_sitio = models.CharField(max_length=60, default="ChambaTex")
    lema = models.CharField(max_length=140, default="La chamba textil, al toque")
    yape_numero = models.CharField("Celular de Yape", max_length=9, blank=True, validators=[celular_valido])
    plin_numero = models.CharField("Celular de Plin", max_length=9, blank=True, validators=[celular_valido])
    pago_titular = models.CharField("Titular que aparece al yapear", max_length=80, blank=True)
    yape_qr = models.ImageField("QR de Yape", upload_to="sitio/", blank=True)
    whatsapp_soporte = models.CharField("WhatsApp de atención", max_length=9, blank=True, validators=[celular_valido])
    horario_activacion = models.CharField(max_length=80, default="8 a. m. a 8 p. m.")
    horas_activacion = models.PositiveSmallIntegerField(default=2)
    correo_contacto = models.EmailField(blank=True)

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
