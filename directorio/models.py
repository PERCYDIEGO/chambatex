from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from sitio.imagenes import almacen_privado, limpiar


class Catalogo(models.Model):
    """Listas que se amplían desde el panel sin tocar código (zonas, prendas, servicios…)."""
    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    orden = models.PositiveSmallIntegerField(default=100)
    activo = models.BooleanField(default=True)
    sinonimos = models.CharField(max_length=200, blank=True, help_text="Otras formas de buscarlo, separadas por coma")

    class Meta:
        abstract = True
        ordering = ["orden", "nombre"]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nombre)[:70]
        super().save(*args, **kwargs)


class Zona(Catalogo):
    class Meta(Catalogo.Meta):
        verbose_name = "zona"


class Prenda(Catalogo):
    class Meta(Catalogo.Meta):
        verbose_name = "prenda"


class Especialidad(Catalogo):
    class Meta(Catalogo.Meta):
        verbose_name = "especialidad de maquinista"
        verbose_name_plural = "especialidades de maquinista"


class Servicio(Catalogo):
    icono = models.CharField(max_length=40, default="ph-wrench", help_text="Nombre de ícono Phosphor")

    class Meta(Catalogo.Meta):
        verbose_name = "servicio"


class TipoMaquina(Catalogo):
    class Meta(Catalogo.Meta):
        verbose_name = "tipo de máquina"
        verbose_name_plural = "tipos de máquina"


class Rubro(Catalogo):
    """Qué vende una tienda: máquinas, telas, hilos, avíos…"""
    icono = models.CharField(max_length=40, default="ph-package", help_text="Nombre de ícono Phosphor")

    class Meta(Catalogo.Meta):
        verbose_name = "rubro de tienda"
        verbose_name_plural = "rubros de tienda"


class Tipo(models.TextChoices):
    TALLER = "taller", "Taller"
    MAQUINISTA = "maquinista", "Maquinista"
    PROVEEDOR = "proveedor", "Proveedor"
    TIENDA = "tienda", "Tienda"


# Puntos que se califican en cada reseña, por tipo de ficha
DIMENSIONES = {
    Tipo.TALLER: ["Calidad", "Cumple plazos", "Paga puntual", "Trato"],
    Tipo.MAQUINISTA: ["Calidad", "Rapidez", "Puntualidad", "Responsable"],
    Tipo.PROVEEDOR: ["Calidad", "Cumple plazos", "Precio justo", "Trato"],
    Tipo.TIENDA: ["Calidad", "Precio justo", "Atención", "Cumple lo ofrecido"],
}
RUTA_TIPO = {
    Tipo.TALLER: "talleres",
    Tipo.MAQUINISTA: "maquinistas",
    Tipo.PROVEEDOR: "proveedores",
    Tipo.TIENDA: "tiendas",
}
TIPO_RUTA = {v: k for k, v in RUTA_TIPO.items()}

# Promedio bayesiano: una ficha con 1 reseña de 5 no gana a otra con 40 reseñas de 4.8
PRIOR_PROMEDIO = 4.0
PRIOR_PESO = 5


class PerfilQuerySet(models.QuerySet):
    def publicos(self):
        return self.filter(activo=True)


class Perfil(models.Model):
    class Disponibilidad(models.TextChoices):
        YA = "ya", "Disponible ya"
        PRONTO = "pronto", "Disponible pronto"
        OCUPADO = "ocupado", "Con trabajo, escucha ofertas"

    class Origen(models.TextChoices):
        REGISTRO = "registro", "Se registró"
        IMPORTADO = "importado", "Importado de anuncios públicos"
        DEMO = "demo", "Dato de ejemplo"

    tipo = models.CharField(max_length=12, choices=Tipo.choices, db_index=True)
    nombre = models.CharField(max_length=90)
    slug = models.SlugField(max_length=110, unique=True)
    dueno = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="perfiles")
    zona = models.ForeignKey(Zona, null=True, blank=True, on_delete=models.SET_NULL, related_name="perfiles")
    descripcion = models.TextField(blank=True, max_length=1500)
    prendas = models.ManyToManyField(Prenda, blank=True, related_name="perfiles")
    # taller
    capacidad_semana = models.PositiveIntegerField("prendas por semana", null=True, blank=True)
    pedido_minimo = models.PositiveIntegerField("pedido mínimo (unidades)", null=True, blank=True)
    busca_personal = models.ManyToManyField(Especialidad, blank=True, related_name="talleres_que_buscan")
    # maquinista
    especialidad = models.ForeignKey(Especialidad, null=True, blank=True, on_delete=models.SET_NULL, related_name="maquinistas")
    modalidad = models.CharField(max_length=40, blank=True, help_text="Destajo, jornal, mensual…")
    tarifa = models.CharField(max_length=60, blank=True, help_text="Ej.: S/ 0.35 por prenda")
    disponibilidad = models.CharField(max_length=10, choices=Disponibilidad.choices, blank=True)
    # proveedor
    servicios = models.ManyToManyField(Servicio, blank=True, related_name="proveedores")
    entrega = models.CharField("tiempo de entrega", max_length=40, blank=True)
    # tienda
    rubros = models.ManyToManyField(Rubro, blank=True, related_name="tiendas")
    # comunes
    anios_experiencia = models.PositiveSmallIntegerField("años de experiencia", null=True, blank=True)
    verificado = models.BooleanField("celular verificado", default=False)
    destacado_hasta = models.DateTimeField(null=True, blank=True)
    activo = models.BooleanField(default=True)
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.REGISTRO)
    origen_ref = models.CharField(max_length=80, blank=True, db_index=True, help_text="Clave en la fuente de importación")
    celular_huella = models.CharField(max_length=64, blank=True, db_index=True,
                                      help_text="Huella del celular público (no se guarda el número) para validar reclamos")
    # actividad en anuncios públicos (solo fichas importadas del buscador): sin textos ni nombres
    anuncios = models.PositiveSmallIntegerField("anuncios vistos", default=0)
    ultimo_anuncio = models.DateField("último anuncio", null=True, blank=True)
    redes = models.CharField("redes donde anuncia", max_length=40, blank=True, help_text="facebook, tiktok, whatsapp")
    enlaces = models.JSONField("anuncios públicos", default=list, blank=True,
                               help_text="Hasta 3 posts de grupos de Facebook o videos de TikTok: [{url, red, fecha}]")
    # por qué está oculta: la sincronización solo vuelve a mostrar lo que ella misma ocultó, nunca lo del equipo
    oculto_por = models.CharField(max_length=10, blank=True, editable=False,
                                  choices=[("", "Equipo o visible"), ("sync", "Ya no sale en el buscador"), ("sin_datos", "Sin datos")])
    # resumen de reseñas, se recalcula al publicar/ocultar una reseña
    num_resenas = models.PositiveIntegerField(default=0)
    promedio = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    promedios_dim = models.JSONField(default=list, blank=True)
    puntaje_orden = models.FloatField(default=0, db_index=True)
    vistas = models.PositiveIntegerField(default=0)
    tiene_dueno = models.BooleanField(default=False, editable=False)
    creado = models.DateTimeField(default=timezone.now)
    actualizado = models.DateTimeField(auto_now=True)

    objects = PerfilQuerySet.as_manager()

    class Meta:
        verbose_name = "ficha"
        indexes = [models.Index(fields=["tipo", "activo", "-tiene_dueno", "-puntaje_orden", "id"], name="perfil_listado"),
                   models.Index(fields=["tipo", "zona"])]

    def __str__(self):
        return self.nombre

    REDES = {"facebook": "Facebook", "tiktok": "TikTok", "whatsapp": "grupos de WhatsApp"}

    @property
    def busca_personal_vigente(self):
        """«Busca personal» solo si es su ficha o el anuncio es de las últimas 2 semanas (el puesto se cubre rápido)."""
        if self.reclamado:
            return True
        return bool(self.ultimo_anuncio and (timezone.localdate() - self.ultimo_anuncio).days <= 14)

    @property
    def actividad_tramo(self):
        """Cuándo anunció, en tramos: la fecha exacta permitiría ubicar el post original y a la persona."""
        if not self.ultimo_anuncio:
            return ""
        dias = (timezone.localdate() - self.ultimo_anuncio).days
        return "esta semana" if dias <= 7 else "este mes" if dias <= 31 else "hace más de un mes"

    @property
    def anuncios_texto(self):
        return "varios anuncios" if self.anuncios >= 3 else "anuncios"

    @property
    def enlaces_vista(self):
        """Los anuncios públicos para la ficha, con la fecha corta en español («21 oct»)."""
        from datetime import date
        salida = []
        for e in self.enlaces or []:
            try:
                fecha = date.fromisoformat(e.get("fecha") or "")
            except ValueError:
                fecha = None
            meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
            salida.append({"url": e["url"], "red": self.REDES.get(e.get("red"), "la red"),
                           "fecha": f"{fecha.day} {meses[fecha.month - 1]}" if fecha else "",
                           "icono": "ph-tiktok-logo" if e.get("red") == "tiktok" else "ph-facebook-logo"})
        return salida

    @property
    def redes_texto(self):
        nombres = [self.REDES.get(r, r) for r in self.redes.split(",") if r]
        return " y ".join([", ".join(nombres[:-1]), nombres[-1]] if len(nombres) > 1 else nombres)

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.nombre)[:90] or self.tipo
            slug, n = base, 2
            while Perfil.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        self.tiene_dueno = self.dueno_id is not None
        if kwargs.get("update_fields") and "dueno" in kwargs["update_fields"]:
            kwargs["update_fields"] = list(kwargs["update_fields"]) + ["tiene_dueno"]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("directorio:ficha", args=[RUTA_TIPO[self.tipo], self.slug])

    @property
    def reclamado(self):
        return self.dueno_id is not None

    @property
    def titulo_publico(self):
        """Fichas importadas sin reclamar: no se muestra el nombre de la persona."""
        if self.reclamado or self.origen != self.Origen.IMPORTADO:
            return self.nombre
        donde = f" en {self.zona.nombre}" if self.zona else " en Lima"
        if self.tipo == Tipo.TIENDA:
            rubro = next(iter(self.rubros.all()), None)
            return f"{rubro.nombre} en {self.zona.nombre if self.zona else 'Lima'}" if rubro else f"Tienda textil{donde}"
        if self.tipo == Tipo.PROVEEDOR:
            servicio = next(iter(self.servicios.all()), None)
            return f"{servicio.nombre}{donde}" if servicio else f"Proveedor textil{donde}"
        prendas = ", ".join(p.nombre.lower() for p in list(self.prendas.all())[:2])
        if prendas:
            return f"Taller de {prendas}{donde}"
        # sin prendas: las máquinas lo distinguen de los demás «Taller de confección en Ate»
        maquinas = " y ".join(m.tipo.nombre.lower() for m in list(self.maquinas.all())[:2])
        return f"Taller con {maquinas}{donde}" if maquinas else f"Taller de confección{donde}"

    @property
    def dimensiones(self):
        return DIMENSIONES[self.tipo]

    @property
    def dims_con_promedio(self):
        return list(zip(self.dimensiones, self.promedios_dim or [0] * len(self.dimensiones)))

    @property
    def destacado(self):
        return bool(self.destacado_hasta and self.destacado_hasta > timezone.now())


class MaquinaPerfil(models.Model):
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="maquinas")
    tipo = models.ForeignKey(TipoMaquina, on_delete=models.PROTECT)
    cantidad = models.PositiveSmallIntegerField(default=1)

    class Meta:
        verbose_name = "máquina"
        unique_together = [("perfil", "tipo")]


def ruta_foto(instancia, nombre):
    return f"fichas/{instancia.perfil_id}/{nombre}"


class FotoPerfil(models.Model):
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.ImageField(upload_to=ruta_foto)
    orden = models.PositiveSmallIntegerField(default=0)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "foto"

    def save(self, *args, **kwargs):
        if self.imagen and not self.imagen.name.endswith(".webp"):
            self.imagen = limpiar(self.imagen)
        super().save(*args, **kwargs)


class Reclamo(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        APROBADO = "aprobado", "Aprobado"
        RECHAZADO = "rechazado", "Rechazado"

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="reclamos")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reclamos")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    prueba = models.ImageField("foto del taller o RUC", upload_to="reclamos/", blank=True, storage=almacen_privado)
    mensaje = models.CharField(max_length=300, blank=True)
    automatico = models.BooleanField(default=False, help_text="Aprobado solo porque el celular coincide")
    creado = models.DateTimeField(default=timezone.now)
    revisado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "reclamo de ficha"
        verbose_name_plural = "reclamos de fichas"

    def save(self, *args, **kwargs):
        if self.prueba and not self.prueba.name.endswith(".webp"):
            self.prueba = limpiar(self.prueba)
        super().save(*args, **kwargs)


class Contacto(models.Model):
    """Cada vez que alguien abre el WhatsApp de una ficha o un aviso.
    Sirve de estadística para el dueño y para frenar a quien recolecta celulares."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contactos")
    perfil = models.ForeignKey(Perfil, null=True, blank=True, on_delete=models.CASCADE, related_name="contactos")
    aviso_id = models.PositiveBigIntegerField(null=True, blank=True)
    creado = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "contacto por WhatsApp"
        verbose_name_plural = "contactos por WhatsApp"
