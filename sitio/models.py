import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.validators import RegexValidator
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone

celular_valido = RegexValidator(r"^9\d{8}$", "Escribe un celular de 9 dígitos que empiece con 9.")


FRECUENCIAS_CARGA = [
    (15, "15 minutos"), (30, "30 minutos"), (60, "1 hora"), (120, "2 horas"), (180, "3 horas"),
    (360, "6 horas"), (720, "12 horas"), (1440, "1 día"), (0, "Solo a mano (pausado)"),
]


def texto_frecuencia(minutos: int) -> str:
    return dict(FRECUENCIAS_CARGA).get(int(minutos), f"{minutos} minutos")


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
    # Percy 14-12-2026: chip aparte del de atención. Vacío = «Alerta al toque» no se vende (solo anotarse)
    whatsapp_alertas = models.CharField(
        "WhatsApp de las alertas", max_length=9, blank=True, default="", db_default="", validators=[celular_valido],
        help_text="Número que manda el resumen diario de «Alerta al toque» (S/ 5). Vacío: el plan no se vende y la gente solo se anota.")
    horario_activacion = models.CharField(max_length=80, default="8 a. m. a 8 p. m.")
    horas_activacion = models.PositiveSmallIntegerField(default=2)
    dias_prueba = models.PositiveSmallIntegerField("días de prueba gratis", default=7, db_default=7,
                                                   help_text="Prueba del plan completo al completar la ficha (foto o descripción). 0 = sin prueba")
    correo_contacto = models.EmailField(blank=True)
    tiktok_usuario = models.CharField("Usuario de TikTok", max_length=50, blank=True,
                                      help_text="@usuario de la cuenta Chambatex en TikTok")
    tiktok_enlace = models.URLField("Enlace de TikTok", blank=True,
                                    help_text="Link al perfil de TikTok (www.tiktok.com/@usuario)")
    tiktok_council = models.CharField("Consejo de diseño", max_length=100, blank=True,
                                     help_text="Referencia al consejo UX/UI o council que aprobó el diseño")
    tiktok_descripcion = models.CharField("Descripción para TikTok", max_length=200, blank=True,
                                         default="Talleres, maquinistas, servicios y textiles. Conectamos taller y cliente.")
    responsable_nombre = models.CharField("Nombre o razón social del responsable", max_length=120, blank=True)
    responsable_ruc = models.CharField("RUC del responsable", max_length=11, blank=True)
    responsable_domicilio = models.CharField("Domicilio legal del responsable", max_length=200, blank=True)
    responsable_correo = models.EmailField("Correo del responsable", blank=True)
    # Redes sociales oficiales del sitio.
    facebook_enlace = models.URLField("Enlace de Facebook", max_length=200, blank=True, default="", db_default="",
                                      help_text="Enlace a la página oficial de Facebook.")
    # Percy 24-11-2026: la PC que trae los leads del buscador avisa que está prendida cada 10 min (se escribe con
    # .update(), nunca con save(), para no pisar lo que el equipo edite aquí al mismo tiempo)
    pc_latido = models.DateTimeField("la PC respondió por última vez", null=True, blank=True, editable=False)
    # Percy 01-12-2026: se cambia desde Telegram (⏱️ Frecuencia) o aquí. 0 = solo cuando se pide a mano.
    actualizar_cada_min = models.PositiveSmallIntegerField(
        "subir leads nuevos solo cada", choices=FRECUENCIAS_CARGA, default=30, db_default=30,
        help_text="La PC revisa cada 5 minutos si ya toca. Una carga tarda unos 10 minutos.")

    class Meta:
        verbose_name = "configuración"
        verbose_name_plural = "configuración"

    def __str__(self):
        return "Configuración del sitio"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        from avisos.alertas import prender_plan
        prender_plan(bool(self.whatsapp_alertas))  # sin número no se puede cumplir: no se vende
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
    Sin pedido, la PC actualiza sola según Configuracion.actualizar_cada_min (por defecto 30 minutos)."""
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


class VisitanteDia(models.Model):
    """Una fila por visitante distinto por día (Percy, 01-12-2026: «cuántas personas
    ingresaron hoy, aunque no se registren; con IPs distintas; yo no debo contar»).

    Ley 29733: NO se guarda la IP. `huella` = sha256(SECRET_KEY|fecha|IP|navegador) y
    `red` = sha256(SECRET_KEY|fecha|IP): cambian cada día y no se pueden revertir. `red`
    sirve para no contar a nadie que comparta la conexión de alguien del equipo ese día.
    """

    fecha = models.DateField(db_index=True)
    huella = models.CharField(max_length=24)
    red = models.CharField(max_length=24, db_index=True)
    primera = models.DateTimeField(default=timezone.now)
    origen = models.CharField(max_length=20, blank=True)
    movil = models.BooleanField(default=False)
    con_cuenta = models.BooleanField(default=False)
    equipo = models.BooleanField(default=False)
    pagina = models.CharField(max_length=120, blank=True)
    # Percy 02-12-2026: de qué video llegó (enlace corto /w/<video>/ o /f/<video>/ de la publicidad)
    campana = models.CharField("video de la publicidad", max_length=30, blank=True, default="", db_default="")

    class Meta:
        verbose_name = "visitante del día"
        verbose_name_plural = "visitantes por día"
        constraints = [models.UniqueConstraint(fields=["fecha", "huella"], name="visitante_dia_unico")]

    def __str__(self):
        return f"{self.fecha} · {self.origen or 'directo'}"


class PasoEmbudo(models.Model):
    """Percy 02-12-2026: «¿no los estamos espantando?». Por qué paso pasó cada visitante del día
    (portada → contenido → le pidió cuenta → registro → pasos 2 y 3), para ver dónde se van.
    Misma huella diaria que VisitanteDia: sin IP ni datos personales."""

    PASOS = [("contenido", "Vio talleres o avisos"), ("pidio_cuenta", "Le pidió cuenta (entrar)"),
             ("registro", "Abrió «Crear cuenta»"), ("paso2", "Creó su cuenta (paso 2: qué hace)"),
             ("paso3", "Llegó al paso 3 (lo básico)"), ("termino", "Terminó el paso 3"),
             ("busqueda_util", "Vio resultados de búsqueda"), ("detalle", "Abrió una ficha o un aviso"),
             ("contacto", "Abrió un canal de contacto"), ("pago_enviado", "Envió un comprobante")]

    fecha = models.DateField(db_index=True)
    huella = models.CharField(max_length=24)
    red = models.CharField(max_length=24, db_index=True)
    paso = models.CharField(max_length=20, choices=PASOS)
    equipo = models.BooleanField(default=False)
    momento = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "paso del embudo"
        verbose_name_plural = "embudo de registro"
        constraints = [models.UniqueConstraint(fields=["fecha", "huella", "paso"], name="paso_embudo_unico")]

    def __str__(self):
        return f"{self.fecha} · {self.paso}"


class Novedad(models.Model):
    """«Para ti» (Percy 03-12-2026): hasta cuándo vio sus novedades cada cuenta y cuándo se le avisó al celular."""
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="novedad")
    vistas_en = models.DateTimeField("abrió «Para ti»", null=True, blank=True)
    avisado_en = models.DateTimeField("último aviso al celular", null=True, blank=True)
    vistas = models.PositiveIntegerField("veces que abrió «Para ti»", default=0)
    # council 03-12-2026: WhatsApp es el canal que llega sin ajustes del celular. Permiso aparte y libre (Ley 29733, Meta).
    whatsapp_si = models.DateTimeField("aceptó avisos por WhatsApp", null=True, blank=True)
    whatsapp_avisado = models.DateTimeField("último aviso por WhatsApp", null=True, blank=True)
    # Percy 07-12-2026: recordatorio semanal (campanita + celular) a quien tiene la ficha incompleta
    ficha_recordada = models.DateTimeField("último recordatorio de completar la ficha", null=True, blank=True)
    # Percy 14-12-2026 («parece que te muestra todo»): qué busca quien no tiene ficha de su tipo (cliente, marca…).
    # {"rol": "cliente", "op": [pk], "prenda": [pk], "zona": pk}; se ignora si cambió de rol. Ver novedades.gustos_de
    gustos = models.JSONField("qué quiere ver en «Para ti»", null=True, blank=True)

    class Meta:
        verbose_name = "novedades de la cuenta"
        verbose_name_plural = "novedades de las cuentas"

    def __str__(self):
        return f"{self.usuario_id} · {self.vistas_en:%d/%m %H:%M}" if self.vistas_en else str(self.usuario_id)


class SuscripcionPush(models.Model):
    """Celular o PC que aceptó avisos de ChambaTex (Web Push del navegador). No guarda el celular: solo la dirección
    que da el navegador y sus claves públicas, que no sirven para nada fuera de este aviso."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="suscripciones_push")
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=60)
    navegador = models.CharField(max_length=60, blank=True)
    creado = models.DateTimeField(default=timezone.now)
    fallos = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "aviso al celular (suscripción)"
        verbose_name_plural = "avisos al celular (suscripciones)"

    def __str__(self):
        return f"{self.usuario_id} · {self.navegador or 'navegador'}"


class Curso(models.Model):
    """Percy 14-12-2026: sección /cursos/ (3 rutas). Todavía no hay clases grabadas: la página muestra el temario y
    anota a quién avisar cuando abra. Todo el texto se edita en el admin."""
    nombre = models.CharField(max_length=60)
    slug = models.SlugField("dirección en la web", max_length=60, unique=True)
    gancho = models.CharField("frase corta", max_length=160, help_text="Va bajo el nombre del curso.")
    nivel = models.CharField(max_length=40, default="Principiante")
    icono = models.CharField("ícono Phosphor", max_length=40, default="ph-book-open")
    aprenderas = models.TextField("qué aprenderás", help_text="Un punto por línea.")
    necesitas = models.TextField("qué necesitas", blank=True, help_text="Un punto por línea.")
    temario = models.TextField(help_text="Cada módulo empieza con «# » (en presenciales, «# Título | 25 min»). Debajo, una clase por línea.")
    proyecto = models.CharField("proyecto final", max_length=240, blank=True)
    muestra_titulo = models.CharField("título de la lección gratis", max_length=80, blank=True)
    muestra = models.TextField("lección gratis", blank=True,
                               help_text="Se ve completa sin pagar, para enganchar. «## » es un subtítulo, «- » una viñeta, «1. » un paso.")
    # Percy 14-12-2026: clases presenciales. Lo que esté vacío sale como «por definir»: nunca se inventa.
    # db_default: el deploy migra antes de publicar y la web vieja todavía inserta sin estas columnas.
    presencial = models.BooleanField("es clase presencial", default=False, db_default=False)
    duracion_min = models.PositiveSmallIntegerField("duración en minutos", null=True, blank=True)
    requisito = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="siguientes",
                                  verbose_name="clase que conviene llevar antes")
    sin_requisito = models.TextField("también entra quien ya sabe", blank=True, default="", db_default="",
                                     help_text="Un punto por línea: lo que debe saber quien no llevó la clase anterior.")
    inicio = models.DateTimeField("fecha y hora", null=True, blank=True, help_text="Vacío = «por definir».")
    lugar = models.CharField(max_length=160, blank=True, default="", db_default="", help_text="Vacío = «por definir».")
    precio = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="Total en soles. Vacío = «por definir».")
    cupos = models.PositiveSmallIntegerField("tamaño del grupo", null=True, blank=True)
    dolores = models.TextField("¿te suena?", blank=True, default="", db_default="", help_text="Problemas que tiene quien la necesita. Uno por línea.")
    resultado = models.CharField("sales con esto", max_length=200, blank=True, default="", db_default="")
    preguntas = models.TextField("preguntas frecuentes", blank=True, default="", db_default="",
                                 help_text="Una por línea: «¿Pregunta? | Respuesta».")
    docente = models.CharField("quién la dicta", max_length=120, blank=True, default="", db_default="", help_text="Vacío = «por definir».")
    orden = models.PositiveSmallIntegerField(default=0)
    activo = models.BooleanField("visible en la web", default=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "curso"
        verbose_name_plural = "cursos"
        ordering = ["orden", "nombre"]

    def __str__(self):
        return self.nombre

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("cursos:detalle", args=[self.slug])

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.pk and self.requisito_id == self.pk:
            raise ValidationError({"requisito": "Una clase no puede pedirse a sí misma."})
        if self.presencial and not self.duracion_min:
            raise ValidationError({"duracion_min": "Pon cuánto dura la clase, en minutos (2 horas = 120)."})

    @property
    def horas(self):
        """«2 horas», «1 hora 30 min» o "" si no se definió."""
        if not self.duracion_min:
            return ""
        h, m = divmod(self.duracion_min, 60)
        return " ".join(x for x in (f"{h} hora{'s' if h != 1 else ''}" if h else "", f"{m} min" if m else "") if x)

    @property
    def horas_n(self):
        """«2» o «1.5», para la tarjeta."""
        return f"{(self.duracion_min or 0) / 60:.2f}".rstrip("0").rstrip(".")

    @property
    def fecha(self):
        """La próxima fecha; una que ya pasó no se muestra."""
        return self.inicio if self.inicio and self.inicio > timezone.now() else None

    @property
    def por_definir(self):
        """«la fecha, el lugar, el precio y quién la dicta»: solo lo que falta."""
        falta = [t for t, v in (("la fecha", self.fecha), ("el lugar", self.lugar), ("el precio", self.precio is not None),
                                ("quién la dicta", self.docente)) if not v]
        return " y ".join([", ".join(falta[:-1]), falta[-1]] if len(falta) > 1 else falta)

    @property
    def lista_dolores(self):
        return self._lineas(self.dolores)

    @property
    def lista_preguntas(self):
        """[{"p": …, "r": …}]; una línea sin respuesta no se muestra."""
        pares = (linea.partition("|") for linea in self._lineas(self.preguntas))
        return [{"p": p.strip(), "r": r.strip()} for p, _, r in pares if r.strip()]

    @property
    def lista_sin_requisito(self):
        return self._lineas(self.sin_requisito)

    # fotos CC0 en static/img/cursos (origen: docs/fotos_cursos.md); un curso nuevo sin foto usa su ícono
    _CON_FOTO = {"aprende-a-coser", "tu-taller", "crea-tu-marca", "saca-tu-marca-primeros-pasos", "saca-tu-marca-a-producir"}

    @property
    def foto(self):
        return f"img/cursos/{self.slug}.webp" if self.slug in self._CON_FOTO else ""

    @property
    def foto_proyecto(self):
        return f"img/cursos/{self.slug}-2.webp" if self.slug in self._CON_FOTO else ""

    @staticmethod
    def _lineas(texto):
        return [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]

    @property
    def lista_aprenderas(self):
        return self._lineas(self.aprenderas)

    @property
    def lista_necesitas(self):
        return self._lineas(self.necesitas)

    @property
    def modulos(self):
        """[{"titulo": …, "clases": […]}] a partir del texto del temario."""
        modulos = []
        for linea in self._lineas(self.temario):
            if linea.startswith("#"):
                titulo, _, dura = linea.lstrip("# ").partition("|")  # «# Título | 25 min»
                modulos.append({"titulo": titulo.strip(), "dura": dura.strip(), "clases": []})
            else:
                if not modulos:
                    modulos.append({"titulo": "Clases", "clases": []})
                modulos[-1]["clases"].append(linea)
        return modulos

    @property
    def n_clases(self):
        return sum(len(m["clases"]) for m in self.modulos)


class InteresCurso(models.Model):
    """«Avísame cuando abra»: un celular por curso. Solo lo ve el equipo en el admin (Ley 29733)."""
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name="interesados")
    celular = models.CharField(max_length=9, validators=[celular_valido])
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                                related_name="cursos_interes")
    creado = models.DateTimeField("pidió el aviso", default=timezone.now)
    avisado = models.DateTimeField("se le avisó", null=True, blank=True)
    politica_version = models.CharField("versión de privacidad aceptada", max_length=16, blank=True)
    # solo en presenciales sin fecha: para decidir dónde y cuándo darlas. Opcionales (Ley 29733: lo mínimo)
    HORARIOS = [("semana-dia", "Lunes a viernes, de día"), ("semana-noche", "Lunes a viernes, de noche"),
                ("sabado", "Sábado"), ("domingo", "Domingo")]
    horario = models.CharField("horario que prefiere", max_length=14, choices=HORARIOS, blank=True, default="", db_default="")
    zona = models.ForeignKey("directorio.Zona", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                             verbose_name="zona que le queda cerca")

    class Meta:
        verbose_name = "interesado en un curso"
        verbose_name_plural = "interesados en cursos"
        ordering = ["-creado"]
        constraints = [models.UniqueConstraint(fields=["curso", "celular"], name="interes_curso_unico")]

    def __str__(self):
        return f"{self.curso} · {self.creado:%d/%m/%Y}"

    @classmethod
    def limpiar(cls):
        """Lo que promete la política: se borra 30 días después de avisar, o al año si el curso no abrió."""
        ahora = timezone.now()
        cls.objects.filter(models.Q(avisado__lt=ahora - timedelta(days=30))
                           | models.Q(avisado=None, creado__lt=ahora - timedelta(days=365))).delete()
