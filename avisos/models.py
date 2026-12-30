from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from directorio.models import Perfil, Zona
from sitio.imagenes import almacen_privado, limpiar

# Percy 07-12-2026: oficios que se piden poco; sus avisos importados se ven 14 días (el resto, 7)
DIAS_OFICIOS_ESCASOS = 14
# Percy 09-12-2026: «máquinas y personal, últimos 30 días los avisos» (servicios, «ofrezco mi trabajo»… siguen en 7)
DIAS_MAQUINAS_PERSONAL = 30
# Avisos del buzón sin ficha: compra de máquinas y venta o compra de ropa por mayor.
REF_SIN_FICHA = "buzon:"
# «A 14 días»: pedidos de clientes, servicios, «ofrezco mi trabajo» y ropa por mayor importados.
DIAS_OTROS_LEADS = 14
PALABRAS_OFICIOS_ESCASOS = ("muestrist", "habilitad", "ayudant")


def tapar_contactos(texto):
    """Sin celulares, correos, enlaces ni usuarios (Ley 29733)."""
    from directorio.management.commands import importar_hipertex as H
    for regla in (H.RE_CORREO, H.RE_ENLACE, H.RE_USUARIO, H.RE_CELULAR, H.RE_CELULAR_CORTO):
        texto = regla.sub(H.OCULTO, texto or "")
    return texto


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
    # «Alerta al toque» (council 14-12-2026): en qué lista de WhatsApp lo puso el equipo de verdad, y si pidió BAJA
    lista = models.CharField("está en la lista de", max_length=60, blank=True, default="", db_default="")
    baja = models.DateTimeField("pidió BAJA", null=True, blank=True)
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
        # Percy 27-11-2026: quien solo vende su máquina (o telas, hilos) y quien solo quiere comprar
        VENTA = "venta", "Vendo"
        COMPRA = "compra", "Busco comprar"

    class Categoria(models.TextChoices):
        MAQUINA = "maquina", "Una máquina o repuesto"
        INSUMO = "insumo", "Telas, hilos o insumos"
        ROPA = "ropa", "Ropa por mayor"

    class EstadoItem(models.TextChoices):
        NUEVA = "nueva", "Nueva"
        USADA = "usada", "Usada"
        REACONDICIONADA = "reacondicionada", "Reacondicionada"

    class Estado(models.TextChoices):
        ACTIVO = "activo", "Activo"
        PAUSADO = "pausado", "Pausado"
        OCULTO = "oculto", "Oculto por moderación"
        # Claude 27-11-2026 (onboarding): el cliente escribe su pedido antes de confirmar el celular; se publica solo al confirmarlo
        ESPERA = "espera", "Se publica al confirmar tu celular"

    # Percy 27-11-2026: cualquiera puede vender su máquina o buscar comprar una (Vendo / Busco comprar al final)
    TIPOS_POR_ROL = {
        "taller": [Tipo.PERSONAL, Tipo.TALLER, Tipo.SERVICIO, Tipo.VENTA, Tipo.COMPRA],
        "maquinista": [Tipo.TRABAJO, Tipo.VENTA, Tipo.COMPRA],
        "proveedor": [Tipo.SERVICIO, Tipo.VENTA, Tipo.COMPRA],
        "tienda": [Tipo.VENTA, Tipo.SERVICIO, Tipo.PERSONAL, Tipo.COMPRA],
        "marca": [Tipo.TALLER, Tipo.VENTA, Tipo.COMPRA],
        "cliente": [Tipo.TALLER, Tipo.VENTA, Tipo.COMPRA],
        "particular": [Tipo.VENTA, Tipo.COMPRA],
    }
    TIPOS_POR_FICHA = TIPOS_POR_ROL
    TIPOS_COMERCIO = (Tipo.VENTA, Tipo.COMPRA)
    ICONOS = {Tipo.PERSONAL: "ph-user-plus", Tipo.TRABAJO: "ph-hand-waving", Tipo.SERVICIO: "ph-scissors", Tipo.TALLER: "ph-storefront",
              Tipo.VENTA: "ph-tag", Tipo.COMPRA: "ph-shopping-bag"}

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
    # Vendo / Busco comprar (Percy 27-11-2026): qué es, para los filtros de /maquinas/ y de Telas e insumos
    categoria = models.CharField("qué vendes o buscas", max_length=8, choices=Categoria.choices, blank=True, db_default="")
    tipo_maquina = models.ForeignKey("directorio.TipoMaquina", null=True, blank=True, on_delete=models.SET_NULL,
                                     verbose_name="tipo de máquina")
    marca = models.CharField("marca", max_length=40, blank=True, db_default="")
    estado_item = models.CharField("estado", max_length=16, choices=EstadoItem.choices, blank=True, db_default="")
    precio = models.DecimalField("precio (S/)", max_digits=9, decimal_places=2, null=True, blank=True,
                                 help_text="En «Busco comprar» es el presupuesto máximo")
    rubro = models.ForeignKey("directorio.Rubro", null=True, blank=True, on_delete=models.SET_NULL, verbose_name="rubro")
    imagen = models.ImageField("foto", upload_to="avisos/%Y/%m/", blank=True, db_default="")
    zona = models.ForeignKey(Zona, null=True, blank=True, on_delete=models.SET_NULL)
    prenda = models.ForeignKey("directorio.Prenda", null=True, blank=True, on_delete=models.SET_NULL,
                               verbose_name="prenda", help_text="Prenda principal de este aviso (en lote, cada aviso tiene su prenda)")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    suscripcion = models.ForeignKey(Suscripcion, null=True, blank=True, on_delete=models.SET_NULL, related_name="avisos",
                                    help_text="Vacío = aviso del plan gratis")
    beneficio = models.ForeignKey("sitio.Beneficio", null=True, blank=True, on_delete=models.SET_NULL, related_name="avisos")
    destacado_hasta = models.DateTimeField("destacado hasta", null=True, blank=True)
    creado = models.DateTimeField(default=timezone.now)
    vence = models.DateTimeField()
    # Multi-aviso lote (Percy 04-12-2026): agrupa avisos creados en el mismo lote
    lote_id = models.UUIDField("ID de lote", null=True, blank=True, db_index=True)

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

    @property
    def destacado(self):
        return bool(self.destacado_hasta and self.destacado_hasta > timezone.now())

    @property
    def postulantes(self):
        from directorio.models import Contacto
        return Contacto.objects.filter(aviso_id=self.pk)

    @property
    def num_postulantes(self):
        """Personas distintas que respondieron (una persona que toca dos veces cuenta una)."""
        return self.postulantes.values("usuario_id").distinct().count()

    @classmethod
    def vigentes(cls):
        # un aviso importado cuya ficha se borró no tiene a quién escribirle: no se muestra (council 19-11-2026)
        # Percy 25-11-2026: los avisos traídos del buscador (sin autor) solo salen 7 días desde que se publicaron
        from directorio.models import DIAS_RECIENTES
        ahora = timezone.now()
        return (cls.objects.filter(estado=cls.Estado.ACTIVO, vence__gt=ahora)
                # Los avisos sin ficha del buzón se contactan por su publicación. La referencia distingue esos avisos
                # de los que se quedaron sin ficha al borrarla.
                .exclude(models.Q(autor__isnull=True, perfil__isnull=True) & ~models.Q(origen_ref__startswith=REF_SIN_FICHA))
                .exclude(autor__isnull=True, perfil__activo=False)  # su ficha se ocultó (p. ej. sin datos): el enlace daría 404 (27-11-2026)
                .exclude(models.Q(autor__isnull=True, creado__lt=ahora - timedelta(days=DIAS_RECIENTES))
                         & ~(models.Q(creado__gte=ahora - timedelta(days=DIAS_OFICIOS_ESCASOS)) & cls.q_oficio_escaso())
                         & ~(models.Q(creado__gte=ahora - timedelta(days=DIAS_MAQUINAS_PERSONAL))
                             & (models.Q(tipo=cls.Tipo.PERSONAL) | models.Q(categoria="maquina")))
                         & ~(models.Q(creado__gte=ahora - timedelta(days=DIAS_OTROS_LEADS))
                             & (models.Q(tipo__in=[cls.Tipo.SERVICIO, cls.Tipo.TRABAJO]) | models.Q(categoria=cls.Categoria.ROPA)))))

    @staticmethod
    def q_oficio_escaso():
        """Percy 07-12-2026 («14 días entonces»): muestrista y ayudante/habilitador se piden poco; sus avisos importados
        se ven 14 días en vez de 7."""
        q = models.Q()
        for palabra in PALABRAS_OFICIOS_ESCASOS:
            q |= models.Q(titulo__icontains=palabra) | models.Q(detalle__icontains=palabra)
        return q

    @property
    def es_comercio(self):
        return self.tipo in (self.Tipo.VENTA, self.Tipo.COMPRA)

    @property
    def que_es(self):
        """«Recta automática Juki · usada» o «Hilos»: lo que se vende o se busca, en corto."""
        if self.categoria == self.Categoria.ROPA:
            return self.Categoria.ROPA.label
        if self.categoria == self.Categoria.MAQUINA:
            partes = [self.tipo_maquina.nombre if self.tipo_maquina_id else "Máquina", self.marca]
        else:
            partes = [self.rubro.nombre if self.rubro_id else "Telas, hilos o insumos"]
        texto = " ".join(p for p in partes if p)
        return f"{texto} · {self.get_estado_item_display().lower()}" if self.estado_item else texto

    def save(self, *args, **kwargs):
        if not self.vence:
            self.vence = timezone.now() + timedelta(days=15)
        # Claude 24-12-2026: una vía de carga guardó 83 avisos con el celular a la vista. Se tapa aquí, venga de donde venga
        if self.origen == self.Origen.IMPORTADO:
            self.titulo, self.detalle = tapar_contactos(self.titulo)[:90], tapar_contactos(self.detalle)[:1200]
        if self.imagen and not getattr(self.imagen, "_committed", True) and not self.imagen.name.endswith(".webp"):
            self.imagen = limpiar(self.imagen.file)  # sin EXIF (ubicación del celular) y liviana
        super().save(*args, **kwargs)


def _almacen_videos():
    from .muestras import almacen_videos
    return almacen_videos()


def _ruta_adjunto(instancia, nombre):
    carpeta = "muestras/videos" if instancia.tipo == "video" else "muestras/fotos"
    return f"{carpeta}/{timezone.now():%Y/%m}/{nombre}"


class AvisoAdjunto(models.Model):
    """Foto o video de la muestra del aviso «Busco taller» (Percy 03-12-2026: para que los talleres coticen)."""

    class Tipo(models.TextChoices):
        FOTO = "foto", "Foto"
        VIDEO = "video", "Video"

    aviso = models.ForeignKey(Aviso, on_delete=models.CASCADE, related_name="adjuntos")
    tipo = models.CharField(max_length=5, choices=Tipo.choices, default=Tipo.FOTO)
    archivo = models.FileField(upload_to=_ruta_adjunto, max_length=200, storage=_almacen_videos)
    orden = models.PositiveSmallIntegerField(default=0)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["orden", "pk"]
        verbose_name = "foto o video de la muestra"
        verbose_name_plural = "fotos y videos de la muestra"


def _trabajos_chocan(a, b):
    """¿Piden cosas distintas? «corte» o «confección» no dice la prenda y no choca con «vestidos»; «bordado» sí es otro pedido."""
    a, b = ({x.strip().casefold() for x in str(t or "").split(",")} - {"", "corte", "confección"} for t in (a, b))
    return not a & b if a and b else bool((a | b) & {"bordado", "estampado", "ojal y botón", "acabados", "patronaje", "bolsillos"})


class PedidoVisto(models.Model):
    """Pedido de un cliente que busca taller, visto en un grupo de confección. Percy 25-11-2026: «serían todos los
    leads de clientes» y luego «los 3»: (1) enlace a su publicación, (2) su WhatsApp vía /contactar/ (exige cuenta,
    el número nunca va en el HTML, máx. MAX_TALLERES talleres por pedido para no llenarlo de mensajes) y (3) el
    equipo lo invita a publicar en ChambaTex. No se guarda su texto ni su nombre. Percy 06-12-2026: sí la foto de
    su post, ya limpia (OCR tapa celulares; sin OCR no se sube). Se borra a los 7 días."""
    MAX_TALLERES = 5

    ref = models.CharField(max_length=64, unique=True, help_text="Huella del anuncio")
    prendas = models.CharField(max_length=120, help_text="Separadas por coma, en minúscula: «polos, shorts»")
    cantidad = models.PositiveIntegerField(null=True, blank=True)
    zona = models.ForeignKey(Zona, null=True, blank=True, on_delete=models.SET_NULL)
    publicado = models.DateTimeField(db_index=True)
    enlace = models.URLField("publicación", max_length=300, blank=True, default="", db_default="")
    whatsapp = models.CharField(max_length=9, blank=True, default="", db_default="", help_text="Nunca se muestra")
    facebook = models.CharField("perfil de Facebook", max_length=120, blank=True, default="", db_default="",
                                help_text="Nunca se muestra: se abre su Messenger vía /contactar/ (02-12-2026)")
    foto = models.CharField(max_length=200, blank=True, default="", db_default="",
                            help_text="Ruta en el Storage (anuncios/…webp), ya pasada por OCR; nunca la cruda")
    captura_original = models.CharField("captura original", max_length=200, blank=True, default="", db_default="",
                                        help_text="Ruta en storage privado (pedidos/pedido-<pk>.webp), visible solo al equipo")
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
        """Percy 09-12-2026: los de los últimos 14 días (antes 7)."""
        return (cls.objects.filter(publicado__gte=timezone.now() - timedelta(days=DIAS_OTROS_LEADS), oculto=False)
                .select_related("zona"))

    @staticmethod
    def _compatibles(a, b):
        """Ningún dato que ambos traen se contradice (lo que falta en uno no cuenta)."""
        return all(not x or not y or x == y for x, y in (
            (a.whatsapp, b.whatsapp), (a.facebook, b.facebook), (a.cantidad, b.cantidad)))

    @classmethod
    def ocultar_repetidos(cls, horas=24, huellas=None):
        """Percy 14-12-2026 (pedidos 571 y 573): el mismo cliente publicó lo mismo en dos grupos y salía dos veces.
        Queda el primero; los demás (mismo contacto, prendas y cantidad, dentro de `horas`) se ocultan. Solo los que
        nadie ha contactado (no toca el cupo de nadie). Reversible: oculto=False. Devuelve cuántos ocultó.
        Percy 29-12-2026 (pedidos 469 y 471): `huellas` {foto: huella del archivo} junta además la misma foto exacta con
        las mismas prendas si el contacto y la cantidad no se contradicen; ahí queda el que tiene a quién escribirle.
        Percy 29-12-2026 (pedidos 438 y 441): el mismo celular dentro de `horas`, con otro nombre o texto, es un solo
        pedido si la prenda y la cantidad no se contradicen; queda el que ya contactaron."""
        vistos, repetidos, fotos, celulares = {}, [], {}, {}
        contactados = set(cls.recientes().filter(contactos__isnull=False).values_list("pk", flat=True))
        for p in cls.recientes().order_by("publicado", "pk"):
            autor = p.whatsapp or p.facebook
            # Sin autor (flyer repetido en varios grupos): mismo pedido solo si coincide también la zona y es del mismo rato.
            clave = (autor, p.prendas, p.cantidad) if autor else (None, p.prendas, p.cantidad, p.zona_id)
            primero = vistos.get(clave)
            if primero is not None and p.publicado - primero < timedelta(hours=horas if autor else 2):
                repetidos.append(p.pk)
                continue
            vistos[clave] = p.publicado
            if p.whatsapp:
                # Si no dicen la misma prenda, solo si son del mismo rato: 329 y 453 pedían 500 y 400 y aquí no se guardó.
                igual = next((o for o in celulares.get(p.whatsapp, ())
                              if p.publicado - o.publicado < timedelta(hours=horas if p.prendas == o.prendas else 2)
                              and (not p.cantidad or not o.cantidad or p.cantidad == o.cantidad)
                              and not _trabajos_chocan(p.prendas, o.prendas)), None)
                if igual and igual.pk in contactados:
                    repetidos.append(p.pk)
                    continue
                if igual and p.pk in contactados:
                    repetidos.append(igual.pk)
                    celulares[p.whatsapp].remove(igual)
                elif igual:
                    repetidos.append(p.pk)
                    continue
                celulares.setdefault(p.whatsapp, []).append(p)
            huella = (huellas or {}).get(p.foto)
            if not huella:
                continue
            otro = fotos.get((huella, p.prendas))
            if (otro is None or p.publicado - otro.publicado >= timedelta(hours=horas)
                    or not cls._compatibles(p, otro)):
                fotos[huella, p.prendas] = p
            elif autor and not (otro.whatsapp or otro.facebook):
                repetidos.append(otro.pk)
                fotos[huella, p.prendas] = p
            else:
                repetidos.append(p.pk)
        return cls.objects.filter(pk__in=repetidos, contactos__isnull=True).update(oculto=True)

    @classmethod
    def contactables(cls):
        """Pedidos recientes con WhatsApp, enlace o Facebook Messenger disponible."""
        return cls.recientes().exclude(whatsapp="", enlace="", facebook="")

    @property
    def contactable(self):
        return len(self.whatsapp) == 9

    @property
    def tiene_facebook(self):
        from directorio.models import PERFIL_FB
        return bool(PERFIL_FB.match(self.facebook or ""))

    @property
    def peso_cupo(self):
        """Medios de cupo que cuesta escribirle: WhatsApp 2 (=1 cliente); solo Messenger o comentario 1 (=½)."""
        return 2 if self.whatsapp else 1

    def texto_contacto(self):
        """Mismo mensaje para WhatsApp, Messenger y comentario (sin «te encontré en ChambaTex»: no publicó aquí)."""
        return (f"Hola, vi tu publicación buscando taller para {self.prendas}. "
                "Tenemos taller y podemos ayudarte. ¿Sigue disponible el pedido?")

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
            for prendas in cls.recientes().exclude(whatsapp="", enlace="", facebook="").values_list("prendas", flat=True):  # solo los contactables
                total += 1
                cuenta.update({p.strip() for p in prendas.split(",") if p.strip()})
            return {"total": total, "prendas": cuenta.most_common(6)}
        return cache.get_or_set("pedidos_vistos:resumen", calcular, 60)  # 60 s: la carga corre desde la PC y no puede borrar la caché de la web


class PedidoContacto(models.Model):
    """Qué taller abrió el WhatsApp de qué pedido: limita a MAX_TALLERES por pedido y frena a quien recolecta."""
    pedido = models.ForeignKey(PedidoVisto, on_delete=models.CASCADE, related_name="contactos")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    beneficio = models.ForeignKey("sitio.Beneficio", null=True, blank=True, on_delete=models.SET_NULL, related_name="pedidos")
    creado = models.DateTimeField(default=timezone.now)
    gratis_sin_respuesta = models.BooleanField(default=False, db_default=False,
                                               help_text="Le escribió gratis porque nadie le había escrito en 48 h (no gasta su cupo)")
    # Percy 14-12-2026: WhatsApp pesa 1 y Messenger o comentario ½ (en medios: 2 y 1). Los de antes quedan en 1.
    peso = models.PositiveSmallIntegerField(default=2, db_default=2,
                                            help_text="Medios de cupo que gastó: 2 = WhatsApp (1), 1 = Messenger o comentario (½)")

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
