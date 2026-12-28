import re

from django.conf import settings
from django.db import models
from django.utils.functional import cached_property
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from sitio.avatar import ACCESORIOOPC, FONDOOPC, GENEROOPC, LENTESOPC, PEINADOPC, PELOOPC, PIELOPC, ROPAOPC, SONRISAOPC
from sitio.imagenes import almacen_privado, limpiar

# perfil de persona en Facebook (maquinistas sin número, 19-11-2026); nunca grupos, posts, login.php ni sharer.php
# participante anónimo de un grupo de Facebook («TaupeRadish2851»): el perfil no lleva a nadie (Percy 01-12-2026)
SEUDONIMO_FB = re.compile(r"^[A-Z][a-z]+[A-Z][a-z]+\d{1,5}$")
PERFIL_FB = re.compile(r"^https://www\.facebook\.com/(\d{5,20}|profile\.php\?id=\d{5,20}|(?![\w.]*\.php$)[A-Za-z0-9.]{5,50})$")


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
    # Percy 27-11-2026: «Recta» agrupa recta mecánica / electrónica / automática; «Remalladora» sus 3, 4 y 5 hilos.
    # Filtrar por el padre trae también a sus hijos (directorio/maquinas.py).
    padre = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="hijos",
                              help_text="Vacío = tipo principal. Ej.: «Recta automática» tiene de padre a «Recta».")

    class Meta(Catalogo.Meta):
        verbose_name = "tipo de máquina"
        verbose_name_plural = "tipos de máquina"


class Rubro(Catalogo):
    """Qué vende una tienda: máquinas, telas, hilos, avíos…"""
    icono = models.CharField(max_length=40, default="ph-user", help_text="Nombre de ícono Phosphor")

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


# Percy 25-11-2026: en las listas solo salen las fichas importadas con un anuncio de los últimos 7 días. Las fichas
# con dueño, las registradas y las de ejemplo salen siempre. Nada se borra: la ficha sigue en su enlace y vuelve a
# las listas apenas el buscador vea un anuncio nuevo suyo.
DIAS_RECIENTES = 7


def q_reciente(prefijo=""):
    """Filtro de «se muestra en listas». prefijo: "" para Perfil, "perfiles__" desde Zona/Prenda, etc."""
    from datetime import timedelta
    corte = timezone.localdate() - timedelta(days=DIAS_RECIENTES)
    return (models.Q(**{f"{prefijo}activo": True})
            & (~models.Q(**{f"{prefijo}origen": "importado"}) | models.Q(**{f"{prefijo}tiene_dueno": True})
               | models.Q(**{f"{prefijo}ultimo_anuncio__gte": corte})))


def q_registrado(prefijo=""):
    """Percy 07-12-2026: «en el directorio solo los que se han registrado en ChambaTex». Fichas activas CON dueño
    (una cuenta real). Las importadas de leads no salen en el Directorio: lo que publicaron va a Avisos."""
    return models.Q(**{f"{prefijo}activo": True}) & models.Q(**{f"{prefijo}dueno__isnull": False})


class PerfilQuerySet(models.QuerySet):
    def publicos(self):
        """Fichas que se pueden abrir por su enlace (también las importadas viejas)."""
        return self.filter(activo=True)

    def recientes(self):
        """Fichas importadas recientes + registradas: SOLO para leads (mural, «talleres que buscan personal»).
        Para listas, conteos y sitemap del Directorio usa registrados()."""
        return self.filter(q_reciente())

    def registrados(self):
        """Lo que sale en el Directorio: solo fichas de cuentas registradas en ChambaTex (ver q_registrado)."""
        return self.filter(q_registrado())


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
    avatar = models.ImageField("foto de perfil o logo", upload_to="avatares/", blank=True,
                               help_text="Cuadrada. Sin foto se muestra un personaje que puedes personalizar aquí abajo.")
    av_piel = models.CharField("piel del dibujo", max_length=12, blank=True, choices=PIELOPC, db_default="")
    av_genero = models.CharField("género del dibujo", max_length=12, blank=True, choices=GENEROOPC, db_default="")
    av_lentes = models.CharField("lentes del dibujo", max_length=12, blank=True, choices=LENTESOPC, db_default="")
    av_pelo = models.CharField("color de cabello", max_length=12, blank=True, choices=PELOOPC, db_default="")
    av_peinado = models.CharField("peinado", max_length=12, blank=True, choices=PEINADOPC, db_default="")
    av_accesorio = models.CharField("color de gorra o pañuelo", max_length=12, blank=True, choices=ACCESORIOOPC, db_default="")
    av_ropa = models.CharField("color de ropa", max_length=12, blank=True, choices=ROPAOPC, db_default="")
    av_fondo = models.CharField("fondo del dibujo", max_length=12, blank=True, choices=FONDOOPC, db_default="")
    av_sonrisa = models.CharField("sonrisa", max_length=12, blank=True, choices=SONRISAOPC, db_default="")
    prendas = models.ManyToManyField(Prenda, blank=True, related_name="perfiles")
    # taller
    capacidad_semana = models.PositiveIntegerField("prendas por semana", null=True, blank=True)
    pedido_minimo = models.PositiveIntegerField("pedido mínimo (unidades)", null=True, blank=True)
    busca_personal = models.ManyToManyField(Especialidad, blank=True, related_name="talleres_que_buscan")
    # maquinista
    especialidad = models.ForeignKey(Especialidad, null=True, blank=True, on_delete=models.SET_NULL, related_name="maquinistas")
    otros_oficios = models.ManyToManyField(Especialidad, blank=True, related_name="maquinistas_adicionales",
                                           verbose_name="otros oficios",
                                            help_text="Oficios adicionales que también ejerce esta persona.")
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
    # Percy 07-12-2026: «el directorio como taller debería tener la información que registró en ChambaTex»
    trabajadores = models.PositiveSmallIntegerField("personas que trabajan", null=True, blank=True)
    direccion = models.CharField("dirección del local", max_length=160, blank=True, db_default="",
                                 help_text="Calle, número, galería o referencia. Solo se muestra si el dueño lo elige.")
    mostrar_direccion = models.BooleanField("mostrar la dirección exacta", default=False, db_default=False,
                                            help_text="Si no, en la ficha solo se ve el distrito.")
    # Percy 14-12-2026: dirección exacta y GPS obligatorios (del taller; del taller o la vivienda en el maquinista).
    # Nunca se muestran al público: sirven para verificar y para buscar «cerca de mí».
    latitud = models.DecimalField("latitud (GPS)", max_digits=9, decimal_places=6, null=True, blank=True)
    longitud = models.DecimalField("longitud (GPS)", max_digits=9, decimal_places=6, null=True, blank=True)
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
                               help_text="Hasta 4 anuncios de referencia: [{url, red, fecha, img}] (img = foto guardada en media)")
    # Percy 18-11-2026: si el anuncio público traía WhatsApp, se puede escribir desde la ficha. Nunca va en el HTML:
    # el botón pasa por /contactar/ (pide cuenta, frena a quien recolecta números y lo registra).
    whatsapp_anuncio = models.CharField("WhatsApp del anuncio", max_length=9, blank=True,
                                        help_text="Celular que la persona puso en su anuncio público")
    # Percy 19-11-2026: maquinistas de Facebook que no ponen número: se les escribe por DM. El nombre se muestra;
    # el enlace al perfil no va en el HTML (pasa por /contactar/facebook/, que pide cuenta y lo registra).
    facebook_nombre = models.CharField("nombre en Facebook", max_length=80, blank=True, db_default="")
    facebook_perfil = models.CharField("perfil de Facebook", max_length=200, blank=True, db_default="")
    # por qué está oculta: la sincronización solo vuelve a mostrar lo que ella misma ocultó, nunca lo del equipo
    oculto_por = models.CharField(max_length=10, blank=True, editable=False,
                                  choices=[("", "Equipo o visible"), ("sync", "Ya no sale en el buscador"), ("sin_datos", "Sin datos")])
    # resumen de reseñas, se recalcula al publicar/ocultar una reseña
    num_resenas = models.PositiveIntegerField(default=0)
    promedio = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    promedios_dim = models.JSONField(default=list, blank=True)
    # reseñas de tratos cerrados en ChambaTex: las que dan derecho al sello y pesan el doble al ordenar
    num_verificadas = models.PositiveIntegerField(default=0)
    promedio_verificado = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    puntaje_orden = models.FloatField(default=0, db_index=True)
    vistas = models.PositiveIntegerField(default=0)
    # embudo 24-11-2026: la prueba gratis del plan completo se da una sola vez por ficha (y una por cuenta/celular)
    prueba_usada = models.DateTimeField(null=True, blank=True, editable=False)
    tiene_dueno = models.BooleanField(default=False, editable=False)
    # Percy 03-12-2026: cuándo el equipo le escribió para que reclame su ficha (no se le repite antes de 30 días)
    invitado_reclamo = models.DateTimeField("invitado a reclamar", null=True, blank=True)
    # Percy 19-11-2026: «taller que da servicio» (ficha) ≠ «taller que busca personal» (aviso). Una ficha importada
    # de taller que solo publicó «se necesita costurero» no sale en el listado de talleres: sale en Avisos.
    da_servicio = models.BooleanField("da servicio", default=True, db_default=True, db_index=True,
                                      help_text="Falso: taller importado que solo publicó avisos de personal")
    creado = models.DateTimeField(default=timezone.now)
    actualizado = models.DateTimeField(auto_now=True)

    objects = PerfilQuerySet.as_manager()

    class Meta:
        verbose_name = "ficha"
        indexes = [models.Index(fields=["tipo", "activo", "-tiene_dueno", "-puntaje_orden", "id"], name="perfil_listado"),
                   models.Index(fields=["tipo", "zona"])]

    def __str__(self):
        return self.nombre

    @property
    def oficios(self):
        if self.tipo != Tipo.MAQUINISTA:
            return []
        nombres, vistos = [], set()
        if self.especialidad_id:
            vistos.add(self.especialidad_id)
            nombres.append(self.especialidad.nombre)
        if self.pk:
            for oficio in self.otros_oficios.all():
                if oficio.pk not in vistos:
                    vistos.add(oficio.pk)
                    nombres.append(oficio.nombre)
        return nombres

    @property
    def oficios_texto(self):
        nombres = self.oficios
        if not nombres:
            return ""
        if len(nombres) > 2:
            return f"{nombres[0]}, {nombres[1]} +{len(nombres) - 2}"
        return " y ".join(nombres)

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
        """Los anuncios públicos para la ficha, con la fecha corta en español («21 oct») y, si se sabe, la hora
        («3:42 p. m.»). Percy 19-11-2026: fecha y hora de publicación + la descripción del anuncio. El enlace lo ve
        todo el mundo; la red de origen (Facebook/TikTok/WhatsApp) solo el admin (plantilla, user.is_staff)."""
        from datetime import date, datetime
        salida = []
        meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
        for e in self.enlaces or []:
            crudo = str(e.get("fecha") or "")
            fecha, hora = None, ""
            try:
                if len(crudo) >= 16:
                    momento = datetime.strptime(crudo[:16], "%Y-%m-%d %H:%M")
                    fecha = momento.date()
                    h12 = momento.hour % 12 or 12
                    hora = f"{h12}:{momento.minute:02d} {'a. m.' if momento.hour < 12 else 'p. m.'}"
                else:
                    fecha = date.fromisoformat(crudo[:10])
            except ValueError:
                fecha = None
            corta = f"{fecha.day} {meses[fecha.month - 1]}" if fecha else ""
            larga = f"{corta} {fecha.year}" if fecha and fecha.year != timezone.localdate().year else corta
            salida.append({"url": e.get("url") or "", "img": e.get("img") or "", "red_slug": e.get("red") or "",
                           "red": self.REDES.get(e.get("red"), "la red"),
                           "fecha": corta, "hora": hora, "fecha_hora": f"{larga}, {hora}" if hora else larga,
                           "iso": crudo[:16].replace(" ", "T") if fecha else "",
                           "texto": e.get("texto") or "",
                           "icono": {"tiktok": "ph-tiktok-logo", "whatsapp": "ph-whatsapp-logo"}.get(e.get("red"), "ph-facebook-logo")})
        return salida

    @property
    def fotos_anuncio(self):
        """Fotos de sus anuncios (referencia), de la más nueva a la más vieja."""
        return [e for e in self.enlaces_vista if e["img"]]

    @cached_property
    def avisos_ahora(self):
        """Percy 07-12-2026: «en directorio también podría aparecer su aviso, como lo que está buscando ahora mismo».
        Sus avisos vigentes que NO son «busca personal» (esos tienen su propia sección): servicio, trabajo, venta,
        compra o «busco taller». Solo de fichas registradas, propios (autor = dueño)."""
        from avisos.models import Aviso
        if not self.dueno_id:
            return []
        return list(Aviso.vigentes().filter(models.Q(perfil=self) | models.Q(perfil__isnull=True, autor_id=self.dueno_id))
                    .exclude(tipo=Aviso.Tipo.PERSONAL).select_related("zona").order_by("-creado")[:3])

    def fotos_de(self, tipo):
        return [f for f in self.fotos.all() if f.tipo == tipo]

    @property
    def grupos_fotos(self):
        return [(c, t, self.fotos_de(c)) for c, t, _ in self.galerias_tipo()]

    @property
    def es_muestrista(self):
        """Muestrista = su oficio principal u otro oficio es «Muestrista» (Percy 07-12-2026)."""
        if self.tipo != Tipo.MAQUINISTA:
            return False
        if self.especialidad_id and self.especialidad.slug == "muestrista":
            return True
        return bool(self.pk) and any(o.slug == "muestrista" for o in self.otros_oficios.all())

    def galerias_tipo(self):
        """(clave, título, texto si está vacía) de las galerías que corresponden a este tipo de ficha."""
        if self.tipo == Tipo.MAQUINISTA:
            salida = [("trabajando", "Trabajando en máquina", "Aún no subió una foto trabajando.")]
            if self.es_muestrista or self.fotos_de("muestras"):
                salida.append(("muestras", "Muestras de prendas que hizo", "Aún no subió fotos de sus muestras."))
            salida.append(("trabajos", "Trabajos hechos", "Aún no subió fotos de sus trabajos."))
            return salida
        salida = [("local", "Fotos del local", "Aún no subió fotos de su local.")]
        if self.tipo in (Tipo.TALLER, Tipo.PROVEEDOR):
            salida.append(("maquinas", "Fotos de las máquinas", "Aún no subió fotos de sus máquinas."))
        if self.tipo != Tipo.TIENDA:
            salida.append(("trabajos", "Trabajos hechos", "Aún no subió fotos de sus trabajos."))
        return salida

    FOTOS_FALTAN = {"local": "del local", "maquinas": "de las máquinas", "trabajos": "de sus trabajos",
                    "trabajando": "trabajando", "muestras": "de sus muestras"}

    def galerias_ficha(self):
        """Council 07-12-2026: galerías con fotos y, aparte, el texto de las vacías en UNA línea para el visitante."""
        llenas, vacias = [], []
        for c, t, v in self.galerias_tipo():
            fotos = self.fotos_de(c)
            (llenas if fotos else vacias).append({"clave": c, "titulo": t, "vacio": v, "fotos": fotos})
        partes = [self.FOTOS_FALTAN[g["clave"]] for g in vacias]
        texto = (", ".join(partes[:-1]) + " ni " + partes[-1]) if len(partes) > 1 else (partes[0] if partes else "")
        return {"llenas": llenas, "vacias": vacias, "faltan_texto": texto}

    def estructura(self):
        """Percy 07-12-2026: la ficha muestra SIEMPRE lo que debería tener según su tipo, aunque esté vacío
        («Aún no lo registró»), para que se vea qué tiene y qué le falta. [{clave, titulo, icono, valor}]"""
        def lista(qs):
            return ", ".join(str(x) for x in qs) or None
        prendas = lista(self.prendas.all()) if self.pk else None
        zona = self.zona.nombre if self.zona_id else None
        donde = (f"{self.direccion}, {zona}" if self.mostrar_direccion and self.direccion and zona else zona)
        anios = f"{self.anios_experiencia} años" if self.anios_experiencia else None
        filas = []
        if self.tipo == Tipo.MAQUINISTA:
            otros = self.oficios[1:]
            filas = [
                ("oficio", "Oficio", "ph-needle", (self.especialidad.nombre if self.especialidad_id else None)),
                ("otros", "También hace", "ph-plus-circle", ", ".join(otros) or None),
                ("prendas", "Prendas en que es experto" if not self.es_muestrista else "Prendas que hace en muestra",
                 "ph-t-shirt", prendas),
                ("experiencia", "Experiencia", "ph-calendar", anios),
                ("tarifa", "Modalidad", "ph-money", self.modalidad or None),
                ("disponibilidad", "Disponibilidad", "ph-clock", self.get_disponibilidad_display() or None),
                ("zona", "Zona", "ph-map-pin", zona),
            ]
        elif self.tipo == Tipo.TIENDA:
            filas = [
                ("rubros", "Qué vende", "ph-package", lista(self.rubros.all()) if self.pk else None),
                ("entrega", "Entrega", "ph-truck", self.entrega or None),
                ("experiencia", "Experiencia", "ph-calendar", anios),
                ("donde", "Dónde está", "ph-map-pin", donde),
            ]
        else:
            if self.tipo == Tipo.PROVEEDOR:
                filas.append(("servicios", "Servicios", "ph-wrench", lista(self.servicios.all()) if self.pk else None))
            filas += [
                ("prendas", "Prendas que trabaja", "ph-t-shirt", prendas),
                ("personal", "Personas que trabajan", "ph-users-three",
                 f"{self.trabajadores} persona{'s' if self.trabajadores != 1 else ''}" if self.trabajadores else None),
            ]
            if self.tipo == Tipo.TALLER:
                filas.append(("capacidad", "Capacidad", "ph-gauge",
                              f"{self.capacidad_semana:,} prendas por semana" if self.capacidad_semana else None))
            filas += [
                ("minimo", "Pedido mínimo", "ph-package", f"{self.pedido_minimo:,} prendas" if self.pedido_minimo else None),
            ]
            if self.tipo == Tipo.PROVEEDOR:
                filas.append(("entrega", "Entrega", "ph-truck", self.entrega or None))
            filas += [("experiencia", "Experiencia", "ph-calendar", anios),
                      ("donde", "Dónde está", "ph-map-pin", donde)]
        return [{"clave": c, "titulo": t, "icono": i, "valor": v} for c, t, i, v in filas]

    @property
    def titulo_estructura(self):
        if self.tipo == Tipo.MAQUINISTA:
            return "Su perfil de muestrista" if self.es_muestrista else "Su perfil de trabajo"
        return {Tipo.TALLER: "Datos del taller", Tipo.PROVEEDOR: "Datos del servicio", Tipo.TIENDA: "Datos de la tienda"}[self.tipo]

    @property
    def titulo_maquinas(self):
        if self.tipo == Tipo.MAQUINISTA:
            return "Máquinas que maneja"
        return "Máquinas del taller" if self.tipo == Tipo.TALLER else "Máquinas y equipos"

    @property
    def fotos_local(self):
        return self.fotos_de("local")

    @property
    def fotos_maquinas(self):
        return self.fotos_de("maquinas")

    @property
    def fotos_trabajos(self):
        return self.fotos_de("trabajos")

    @property
    def avisos_personal(self):
        """Sus avisos «busca personal» vigentes (propios o importados de sus anuncios públicos), del más nuevo."""
        from avisos.models import Aviso
        vistos, salida = set(), []
        for a in (self.avisos.filter(tipo=Aviso.Tipo.PERSONAL, estado=Aviso.Estado.ACTIVO,
                                     vence__gt=timezone.now()).order_by("-creado", "-pk")[:18]):
            clave = (a.creado, a.titulo, a.detalle)
            if clave in vistos:
                continue
            vistos.add(clave)
            salida.append(a)
            if len(salida) == 6:
                break
        return salida

    @property
    def primer_enlace(self):
        """El anuncio más reciente que tiene enlace (el primero puede ser solo un afiche de WhatsApp)."""
        return next((e for e in self.enlaces_vista if e["url"]), None)

    @property
    def ultimo_anuncio_texto(self):
        """El anuncio más reciente que trae descripción (para «Acerca de» cuando el dueño no escribió nada)."""
        return next((e for e in self.enlaces_vista if e["texto"]), None)

    @staticmethod
    def _momento(fecha, etiqueta):
        meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
        momento = timezone.localtime(fecha)
        h12 = momento.hour % 12 or 12
        hora = f"{h12}:{momento.minute:02d} {'a. m.' if momento.hour < 12 else 'p. m.'}"
        corta = f"{momento.day} {meses[momento.month - 1]}"
        larga = f"{corta} {momento.year}" if momento.year != timezone.localdate().year else corta
        return {"fecha": corta, "hora": hora, "texto": f"{larga}, {hora}",
                "iso": momento.strftime("%Y-%m-%dT%H:%M"), "etiqueta": etiqueta}

    @property
    def ficha_creada_momento(self):
        return self._momento(self.creado, "Ficha creada")

    @property
    def ultimo_anuncio_momento(self):
        """Fecha y hora de la publicación más reciente: servicio o «busca personal» de Hipertex."""
        from avisos.models import Aviso

        mejor = None
        for e in self.enlaces_vista:
            if e["iso"] and (mejor is None or e["iso"] > mejor["iso"]):
                mejor = {"fecha": e["fecha"], "hora": e["hora"], "texto": e["fecha_hora"],
                         "iso": e["iso"], "etiqueta": "Último anuncio"}
        a = (self.avisos.filter(tipo=Aviso.Tipo.PERSONAL, estado=Aviso.Estado.ACTIVO)
             .order_by("-creado").first())
        if a and (mejor is None or a.creado.strftime("%Y-%m-%dT%H:%M") > mejor["iso"]):
            mejor = self._momento(a.creado, "Busca personal")
        if mejor:
            return mejor
        # Sin anuncio, o con una fecha de anuncio sin hora: se muestra cuándo se creó la ficha, con su hora
        # real (Percy 14-12-2026: toda ficha debe mostrar fecha y hora).
        return self.ficha_creada_momento

    @property
    def fechas_tarjeta(self):
        """Percy 28-12-2026: en el Directorio, siempre la fecha de su aviso (si tiene) y la de la ficha."""
        meses = "ene feb mar abr may jun jul ago set oct nov dic".split()
        fechas, momento, dia = [], self.ultimo_anuncio_momento, self.ultimo_anuncio
        aviso = getattr(self, "aviso_ahora", None)  # lo pone la vista del Directorio
        if aviso:
            fechas.append(self._momento(aviso.creado, "Aviso"))
        if momento and momento["etiqueta"] != "Ficha creada":
            fechas.append(momento)
        elif dia:  # del anuncio solo se sabe el día, no la hora
            corta = f"{dia.day} {meses[dia.month - 1]}"
            fechas.append({"texto": f"{corta} {dia.year}" if dia.year != timezone.localdate().year else corta,
                           "iso": dia.isoformat(), "etiqueta": "Último anuncio"})
        return fechas + [self.ficha_creada_momento]

    @property
    def busca_personal_visible(self):
        return bool(self.tipo == "taller" and self.busca_personal_vigente
                    and (self.busca_personal.all() or self.avisos_personal))

    @property
    def portada_anuncio(self):
        f = next((e["img"] for e in (self.enlaces or []) if e.get("img")), "")
        return f

    @property
    def tiene_whatsapp(self):
        return bool(self.dueno_id or len(self.whatsapp_anuncio) == 9)

    @property
    def tiene_facebook(self):
        """Sin WhatsApp pero con perfil de Facebook del anuncio: se le escribe por mensaje en Facebook.
        Council 19-11-2026: solo si anunció en los últimos 60 días (el perfil o el nombre pueden cambiar; dato mínimo)."""
        from datetime import date, timedelta
        reciente = bool(self.ultimo_anuncio and self.ultimo_anuncio >= date.today() - timedelta(days=60))
        return bool(not self.reclamado and not self.tiene_whatsapp and self.facebook_nombre and reciente
                    and PERFIL_FB.match(self.facebook_perfil or "") and not SEUDONIMO_FB.match(self.facebook_nombre))

    @property
    def redes_texto(self):
        nombres = [self.REDES.get(r, r) for r in self.redes.split(",") if r]
        return " y ".join([", ".join(nombres[:-1]), nombres[-1]] if len(nombres) > 1 else nombres)

    def _slug_libre(self):
        base = slugify(self.nombre)[:90] or self.tipo
        slug, n = base, 2
        while (Perfil.objects.filter(slug=slug).exclude(pk=self.pk).exists()
               or SlugAnterior.objects.filter(slug=slug).exclude(perfil_id=self.pk).exists()):
            slug, n = f"{base}-{n}", n + 1
        return slug

    def renombrar_direccion(self):
        """Claude 27-11-2026 (Percy): si el dueño cambia el nombre, la dirección también cambia y la antigua redirige."""
        nuevo = self._slug_libre()
        if not self.pk or nuevo == self.slug or slugify(self.nombre)[:90] == self.slug:
            return False
        SlugAnterior.objects.get_or_create(slug=self.slug, defaults={"perfil": self})
        SlugAnterior.objects.filter(slug=nuevo, perfil=self).delete()  # volvió a un nombre que ya tuvo
        self.slug = nuevo
        Perfil.objects.filter(pk=self.pk).update(slug=nuevo)
        return True

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._slug_libre()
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
            maquinas = " y ".join(m.tipo.nombre.lower() for m in list(self.maquinas_publicas)[:2])
            if rubro and rubro.slug == "maquinas-de-coser" and maquinas:  # council 19-11: que se distingan entre sí
                return f"Venta de {maquinas}{donde}"
            return f"{rubro.nombre} en {self.zona.nombre if self.zona else 'Lima'}" if rubro else f"Tienda textil{donde}"
        if self.tipo == Tipo.PROVEEDOR:
            servicio = next(iter(self.servicios.all()), None)
            return f"{servicio.nombre}{donde}" if servicio else f"Proveedor textil{donde}"
        if self.tipo == Tipo.MAQUINISTA:  # persona: su oficio, nunca su nombre (19-11-2026)
            # en palabras del taller: «maquinista de recta y remalle» (council 19-11-2026)
            oficio = {"rectista": "recta", "remalladora": "remalle", "recubridora": "recubierto", "tapetera": "tapete",
                      "collaretera": "collareta", "cortador": "corte", "muestrista": "muestras"}
            if (self.especialidad and self.especialidad.slug in ("cortador", "planchador", "bordador")
                    and len(self.oficios) < 2):
                return f"{self.especialidad.nombre}{donde}"
            maquinas = " y ".join(oficio.get(m.tipo.slug, m.tipo.nombre.lower()) for m in list(self.maquinas_publicas)[:2])
            if maquinas:
                return f"Maquinista de {maquinas}{donde}"
            labores = [oficio.get(n.lower(), n.lower()) for n in self.oficios]
            return f"Maquinista de {' y '.join(labores[:2])}{donde}" if labores else f"Maquinista{donde}"
        prendas = ", ".join(p.nombre.lower() for p in list(self.prendas.all())[:2])
        if prendas:
            return f"Taller de {prendas}{donde}"
        # sin prendas: las máquinas lo distinguen de los demás «Taller de confección en Ate»
        maquinas = " y ".join(m.tipo.nombre.lower() for m in list(self.maquinas_publicas)[:2])
        return f"Taller con {maquinas}{donde}" if maquinas else f"Taller de confección{donde}"

    @property
    def dimensiones(self):
        return DIMENSIONES[self.tipo]

    @property
    def dims_con_promedio(self):
        return list(zip(self.dimensiones, self.promedios_dim or [0] * len(self.dimensiones)))

    @property
    def muy_recomendado(self):
        """Sello de confianza: 3 reseñas de tratos cerrados aquí y promedio 4.7 o más (no se compra con 5 estrellas)."""
        return self.num_verificadas >= 3 and float(self.promedio_verificado) >= 4.7

    @property
    def verificacion_o_none(self):
        try:
            return self.verificacion
        except Exception:
            return None

    @property
    def verificado_docs(self):
        """Sello «Verificado»: el equipo revisó sus documentos y sigue vigente (Percy 03-12-2026)."""
        v = self.verificacion_o_none
        return bool(v and v.vigente)

    @property
    def destacado(self):
        return bool(self.destacado_hasta and self.destacado_hasta > timezone.now())

    def datos_ficha(self):
        """Percy 07-12-2026 («no veo las fotos de sus máquinas ni su serie, cantidad de personal, descripción,
        dirección, recibo…»): lo que hace confiable una ficha, según su tipo. [{clave, titulo, listo, url, icono}].
        Lo usan la lista «Tu ficha: X de N» del dueño, el bloque «Confianza» y el recordatorio semanal."""
        from django.urls import reverse
        editar = reverse("directorio:mi_ficha")
        maquinas = list(self.maquinas.all())
        fotos_tipo = {f.tipo for f in self.fotos.all()}
        v = self.verificacion_o_none
        items = [("avatar", "Foto o logo", bool(self.avatar), editar + "#id_avatar", "ph-image"),
                 ("descripcion", "Descripción breve", bool((self.descripcion or "").strip()), editar + "#id_descripcion", "ph-article")]
        if self.tipo == Tipo.MAQUINISTA:
            items += [
                ("direccion", "Dirección de tu vivienda", bool((self.direccion or "").strip()), editar + "#id_direccion", "ph-map-pin"),
                ("gps", "Activar tu ubicación", self.tiene_gps, editar + "#ubicacion-gps", "ph-crosshair"),
                ("oficio", "Tu oficio", bool(self.especialidad_id), editar + "#id_especialidad", "ph-needle"),
                ("prendas", "Prendas en que eres experto", bool(self.pk and self.prendas.exists()), editar + "#id_prendas", "ph-t-shirt"),
                ("maquinas", "Máquinas que manejas", bool(maquinas), editar + "#maquinas", "ph-gear"),
                ("trabajando", "Foto tuya trabajando", "trabajando" in fotos_tipo, editar + "#fotos", "ph-camera"),
            ]
            if self.es_muestrista:
                items.append(("muestras", "Fotos de tus muestras", "muestras" in fotos_tipo, editar + "#fotos", "ph-images"))
            else:
                items.append(("trabajos", "Fotos de trabajos hechos", "trabajos" in fotos_tipo, editar + "#fotos", "ph-images"))
        else:
            if self.tipo in (Tipo.TALLER, Tipo.PROVEEDOR):
                items.append(("personal", "Cuántas personas trabajan", bool(self.trabajadores), editar + "#id_trabajadores", "ph-users-three"))
            items.append(("direccion", "Dirección del local", bool((self.direccion or "").strip()), editar + "#id_direccion", "ph-map-pin"))
            items.append(("gps", "Activar tu ubicación", self.tiene_gps, editar + "#ubicacion-gps", "ph-crosshair"))
            if self.tipo in (Tipo.TALLER, Tipo.PROVEEDOR):
                items.append(("maquinas", "Tus máquinas", bool(maquinas), editar + "#maquinas", "ph-gear"))
                if maquinas:  # council 07-12: sin máquinas, foto y serie no cuentan como 3 pendientes por una sola acción
                    items += [
                        ("fotos_maquinas", "Foto de cada máquina", all(m.foto for m in maquinas), editar + "#maquinas", "ph-camera"),
                        ("serie", "Serie de cada máquina",
                         all(len(m.series) >= (m.cantidad or 1) and not m.serie_repetida for m in maquinas),
                         editar + "#maquinas", "ph-tag"),
                    ]
            items.append(("local", "Fotos del local", "local" in fotos_tipo, editar + "#fotos", "ph-storefront"))
        if self.tipo in (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR):
            items.append(("verificado", "Verificar con recibo" if self.tipo != Tipo.MAQUINISTA else "Verificar con DNI",
                          bool(v and v.vigente),
                          reverse("directorio:verificar"), "ph-shield-check"))
        return [{"clave": c, "titulo": t, "listo": ok, "url": u, "icono": i, "para": PARA_QUE.get(c, "")}
                for c, t, ok, u, i in items]

    @property
    def tiene_gps(self):
        return self.latitud is not None and self.longitud is not None

    def avance_ficha(self):
        # council 07-12: se usa varias veces por página (lista del dueño, «Confianza»): se calcula una vez
        if getattr(self, "_avance", None) is not None:
            return self._avance
        datos = self.datos_ficha()
        listos = sum(1 for d in datos if d["listo"])
        faltan = [d for d in datos if not d["listo"]]
        # al visitante: solo fotos y máquinas (la descripción ya la dice «Acerca de»; el recibo, el bloque)
        publico = [PUBLICO[d["clave"]] for d in faltan if d["clave"] in PUBLICO]
        self._avance = {"datos": datos, "listos": listos, "total": len(datos), "faltan": faltan,
                        "faltan_texto": (", ".join(publico[:-1]) + " ni " + publico[-1]) if len(publico) > 1 else "".join(publico),
                        "pct": round(100 * listos / len(datos)) if datos else 100}
        return self._avance

    @property
    def total_maquinas(self):
        return sum(m.cantidad or 1 for m in self.maquinas.all())

    @property
    def maquinas_publicas(self):
        """Máquinas cuya existencia puede respaldarse con foto; los oficios del maquinista son habilidades."""
        maquinas = list(self.maquinas.all())
        return maquinas if self.tipo == Tipo.MAQUINISTA else [m for m in maquinas if m.foto]

    @property
    def maquinas_con_foto(self):
        return sum(1 for m in self.maquinas.all() if m.foto)

    @property
    def maquinas_con_serie(self):
        return sum(len(m.series) for m in self.maquinas.all() if not m.serie_repetida)


# Para qué sirve cada dato (recordatorio en «Para ti») y cómo se le dice al visitante lo que falta (council UX 07-12-2026)
PARA_QUE = {"avatar": "Los clientes lo ven primero", "descripcion": "Cuenta qué haces en dos líneas",
            "personal": "Muestra tu capacidad", "direccion": "Sirve para verificar tu local",
            "gps": "Te recomendamos clientes y talleres cerca de ti; no se muestra al público",
            "maquinas": "Te buscan por la máquina que su prenda necesita", "fotos_maquinas": "Prueba que las tienes",
            "serie": "Hace única a cada máquina", "local": "Da confianza antes del primer pedido",
            "verificado": "Te da el sello «Verificado»", "oficio": "Los talleres te buscan por tu oficio",
            "tarifa": "Evita preguntas de más", "trabajos": "Muestra la calidad de tu trabajo",
            "prendas": "Te buscan por la prenda que dominas", "trabajando": "Prueba que manejas la máquina",
            "muestras": "Los clientes eligen muestrista viendo sus muestras"}
PUBLICO = {"maquinas": "sus máquinas", "fotos_maquinas": "fotos de sus máquinas", "local": "fotos de su local",
           "trabajos": "fotos de sus trabajos", "personal": "cuántas personas trabajan",
           "trabajando": "una foto trabajando", "muestras": "fotos de sus muestras", "prendas": "en qué prendas es experto"}


class MaquinaPerfil(models.Model):
    class Estado(models.TextChoices):
        NUEVA = "nueva", "Nueva"
        USADA = "usada", "Usada"
        REACONDICIONADA = "reacondicionada", "Reacondicionada"

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="maquinas")
    tipo = models.ForeignKey(TipoMaquina, on_delete=models.PROTECT)
    marca = models.CharField("marca", max_length=40, blank=True)
    estado = models.CharField("estado", max_length=16, choices=Estado.choices, blank=True, db_index=True)
    cantidad = models.PositiveSmallIntegerField(default=1)
    # Percy 05-12-2026: diferencia entre "poseo" (máquinas que el taller tiene) y "vendo" (máquinas que el taller ofrece)
    en_venta = models.BooleanField("en venta", default=False, db_index=True,
                                    help_text="Solo las máquinas marcadas como 'en venta' aparecen en /maquinas/")
    foto = models.ImageField("foto de la máquina", upload_to="fichas/maquinas/", blank=True, db_default="")  # Percy 07-12-2026
    # Percy 07-12-2026: «su serie, el cual lo hace único». Completa solo la ve el equipo; en la ficha, los últimos 4.
    serie = models.CharField("número de serie", max_length=200, blank=True, db_default="",
                             help_text="Uno por máquina, separados por coma. En tu ficha solo se ven los últimos 4 dígitos.")
    serie_repetida = models.BooleanField("serie ya registrada en otra ficha", default=False, db_default=False,
                                         editable=False, db_index=True)

    @staticmethod
    def normalizar_series(texto):
        """«jk-8821 4a, JK88214A» → ['JK88214A']: sin espacios ni guiones, en mayúsculas y sin repetir."""
        import re
        salida = []
        if not isinstance(texto, str):  # recién creada: db_default aún no es texto
            return salida
        for parte in re.split(r"[,;/\n]+", texto):
            s = re.sub(r"[^A-Z0-9]", "", parte.upper())
            if len(s) >= 4 and s not in salida:
                salida.append(s)
        return salida

    @property
    def series(self):
        return self.normalizar_series(self.serie)

    @property
    def series_publicas(self):
        """Solo los últimos 4 (Percy 07-12-2026); si otra ficha registró la misma serie, no se muestra hasta revisarla."""
        if self.serie_repetida:
            return []
        return [f"…{s[-4:]}" for s in self.series]

    def otras_con_misma_serie(self):
        """Máquinas de OTRAS fichas con alguna de estas series."""
        return self.con_series(self.series, excluir_perfil=self.perfil_id)

    @classmethod
    def con_series(cls, series, excluir_perfil=None):
        """Máquinas con alguna de esas series (se filtra en la base y se confirma en Python)."""
        series = set(series)
        if not series:
            return cls.objects.none()
        q = models.Q()
        for s in series:
            q |= models.Q(serie__contains=s)
        candidatas = cls.objects.filter(q)
        if excluir_perfil:
            candidatas = candidatas.exclude(perfil_id=excluir_perfil)
        ids = [m.pk for m in candidatas.only("pk", "serie") if series & set(m.series)]
        return cls.objects.filter(pk__in=ids)

    @classmethod
    def recalcular_repetidas(cls, series):
        """Vuelve a marcar las máquinas que comparten alguna de esas series (al guardar o borrar otra)."""
        for m in cls.con_series(series).only("pk", "perfil_id", "serie", "serie_repetida"):
            repetida = bool(m.series) and m.otras_con_misma_serie().exists()
            if repetida != m.serie_repetida:
                cls.objects.filter(pk=m.pk).update(serie_repetida=repetida)

    def save(self, *args, **kwargs):
        antes_series = []
        if self.pk:
            antes_series = self.normalizar_series(type(self).objects.filter(pk=self.pk).values_list("serie", flat=True).first())
        if isinstance(self.serie, str):
            self.serie = ", ".join(self.series)
        cambio_serie = set(antes_series) != set(self.series) or not self.pk
        if cambio_serie:  # council 07-12: solo se busca en la base si la serie cambió
            self.serie_repetida = bool(self.series) and self.otras_con_misma_serie().exists()
        self._recalcular = (set(antes_series) | set(self.series)) if cambio_serie else set()
        if self.foto and getattr(self.foto, "_committed", True) is False and not self.foto.name.endswith(".webp"):
            try:  # recién subida: se le quitan la ubicación y los datos ocultos, como a las fotos de la ficha
                self.foto = limpiar(self.foto)
            except Exception:
                self.foto = None  # QA: nunca se publica una foto que no se pudo limpiar (podría traer GPS)
        if self.pk:  # foto cambiada o quitada: la anterior deja de estar en línea
            antes = type(self).objects.filter(pk=self.pk).values_list("foto", flat=True).first()
            if antes and antes != (self.foto.name if self.foto else ""):
                self.foto.storage.delete(antes)
        super().save(*args, **kwargs)
        if getattr(self, "_recalcular", None):
            type(self).recalcular_repetidas(self._recalcular)

    class Meta:
        verbose_name = "máquina"
        unique_together = [("perfil", "tipo")]


def ruta_foto(instancia, nombre):
    return f"fichas/{instancia.perfil_id}/{nombre}"


class FotoPerfil(models.Model):
    class Tipo(models.TextChoices):  # Percy 07-12-2026: foto del local, de las máquinas o de trabajos hechos
        LOCAL = "local", "El local"
        MAQUINAS = "maquinas", "Las máquinas"
        TRABAJOS = "trabajos", "Trabajos hechos"
        # Percy 07-12-2026: «maquinistas su foto trabajando… muestristas que puedan cargar un grupo de muestras»
        TRABAJANDO = "trabajando", "Trabajando en máquina"
        MUESTRAS = "muestras", "Muestras de prendas"

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.ImageField(upload_to=ruta_foto)
    tipo = models.CharField("qué muestra", max_length=10, choices=Tipo.choices, default=Tipo.TRABAJOS,
                            db_default=Tipo.TRABAJOS)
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


class SlugAnterior(models.Model):
    """Dirección que tuvo una ficha antes de renombrarse: /talleres/<slug-viejo>/ redirige a la nueva (27-11-2026)."""
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="slugs_anteriores")
    slug = models.SlugField(max_length=110, unique=True)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "dirección anterior"
        verbose_name_plural = "direcciones anteriores"

    def __str__(self):
        return self.slug


class VistaDia(models.Model):
    """Visitas de una ficha por día (para las estadísticas del dueño). Se llena al volcar las visitas."""
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="vistas_dia")
    fecha = models.DateField(db_index=True)
    n = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "visitas por día"
        verbose_name_plural = "visitas por día"
        constraints = [models.UniqueConstraint(fields=["perfil", "fecha"], name="vistadia_unica")]


class Contacto(models.Model):
    """Cada vez que alguien abre el WhatsApp de una ficha o un aviso.
    Sirve de estadística para el dueño y para frenar a quien recolecta celulares."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contactos")
    perfil = models.ForeignKey(Perfil, null=True, blank=True, on_delete=models.CASCADE, related_name="contactos")
    aviso_id = models.PositiveBigIntegerField(null=True, blank=True)
    beneficio = models.ForeignKey("sitio.Beneficio", null=True, blank=True, on_delete=models.SET_NULL, related_name="contactos")
    destacada = models.BooleanField("postulación destacada", default=False, db_default=False)
    creado = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "contacto por WhatsApp"
        verbose_name_plural = "contactos por WhatsApp"


# ---------- Verificación (Percy 03-12-2026) ----------
# «Tenemos que tener certificaciones para talleres: recibo de agua o luz, constancia de propietario o comprobante del
# alquiler, fotos de las máquinas y del personal trabajando… Para talleres, maquinistas y proveedores, pero que no sean
# obligatorios al inicio sino cuando ya se va a hacer trato». Los documentos van al almacén PRIVADO (Ley 29733): solo
# los ve el equipo, nunca salen en la web y se borran 30 días después de revisarlos. En la ficha solo queda el sello.

TIPOS_VERIFICABLES = (Tipo.TALLER, Tipo.MAQUINISTA, Tipo.PROVEEDOR)
DIAS_SELLO = 365


def ruta_doc_verificacion(instancia, nombre):
    import uuid
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else "bin"
    v = instancia.verificacion
    carpeta = v.perfil_id if v.perfil_id else f"cuenta-{v.usuario_id}"
    return f"verificacion/{carpeta}/{uuid.uuid4().hex}.{ext}"


class Verificacion(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Sin enviar"
        REVISION = "revision", "En revisión"
        APROBADA = "aprobada", "Verificado"
        RECHAZADA = "rechazada", "Falta corregir"

    perfil = models.OneToOneField(Perfil, on_delete=models.CASCADE, related_name="verificacion", null=True, blank=True)
    # Percy 07-12-2026: «que todos puedan verificarse… taller, maquinista, cliente». Cliente y marca no tienen ficha:
    # su verificación va a la cuenta (cliente: DNI; marca: DNI y ficha RUC).
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verificacion_cuenta",
                                   null=True, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.BORRADOR, db_index=True)
    num_maquinas = models.PositiveSmallIntegerField("máquinas en el local", null=True, blank=True)
    num_personas = models.PositiveSmallIntegerField("personas que trabajan", null=True, blank=True)
    permiso_fotos = models.BooleanField("las personas de las fotos dieron permiso", default=False)
    video_url = models.URLField("video del taller", max_length=300, blank=True,
                                help_text="Enlace al video corto del taller (YouTube, Facebook, TikTok o Drive).")
    # Sellos que quedan grabados al aprobar: los documentos se borran a los 30 días y el sello debe seguir.
    tiene_direccion = models.BooleanField(default=False, editable=False)
    tiene_capacidad = models.BooleanField(default=False, editable=False)
    tiene_personal = models.BooleanField(default=False, editable=False)
    tiene_identidad = models.BooleanField(default=False, editable=False)
    tiene_trabajo = models.BooleanField(default=False, editable=False)
    tiene_ruc = models.BooleanField(default=False, editable=False, db_default=False)
    capacidad_total = models.PositiveSmallIntegerField("máquinas comprobadas", null=True, blank=True, editable=False)
    capacidad_detalle = models.CharField("detalle de máquinas", max_length=200, blank=True, editable=False)
    nota = models.CharField("qué falta corregir", max_length=300, blank=True,
                            help_text="Si rechazas, escribe qué debe corregir. La persona lo ve en «Verificar».")
    enviada = models.DateTimeField(null=True, blank=True)
    revisada = models.DateTimeField(null=True, blank=True)
    revisada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    vence = models.DateTimeField(null=True, blank=True)
    docs_borrados = models.BooleanField(default=False, editable=False)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "verificación"
        verbose_name_plural = "verificaciones"
        constraints = [models.CheckConstraint(
            condition=models.Q(perfil__isnull=False) | models.Q(usuario__isnull=False), name="verificacion_de_ficha_o_cuenta")]

    def __str__(self):
        return f"{self.nombre} ({self.get_estado_display()})"  # sin el celular (council 07-12)

    @property
    def tipo(self):
        """Tipo de ficha, o el rol de la cuenta (cliente / marca) si no tiene ficha."""
        if self.perfil_id:
            return self.perfil.tipo
        return getattr(self.usuario, "rol", "") or "cliente"

    @property
    def tipo_display(self):
        if self.perfil_id:
            return self.perfil.get_tipo_display()
        return "Marca" if self.tipo == "marca" else "Cliente"

    @property
    def nombre(self):
        return self.perfil.nombre if self.perfil_id else getattr(self.usuario, "nombre", "")

    @property
    def dueno(self):
        return self.perfil.dueno if self.perfil_id else self.usuario

    @property
    def sello_ruc(self):
        return self.vigente and self.tiene_ruc

    @property
    def vigente(self):
        return self.estado == self.Estado.APROBADA and bool(self.vence and self.vence > timezone.now())

    # Cada nivel es su propio sello (Percy 03-12-2026). El sello de dirección es el «Verificado» general.
    @property
    def sello_direccion(self):
        return self.vigente and self.tiene_direccion

    @property
    def sello_capacidad(self):
        return self.vigente and self.tiene_capacidad

    @property
    def sello_personal(self):
        return self.vigente and self.tiene_personal

    @property
    def sello_identidad(self):
        return self.vigente and self.tiene_identidad

    @property
    def sello_trabajo(self):
        return self.vigente and self.tiene_trabajo

    @property
    def sellos(self):
        """Los niveles que se muestran en la ficha, con su estado."""
        if not self.perfil_id:  # cliente o marca (Percy 07-12-2026)
            salida = [{"clave": "identidad", "titulo": "DNI revisado", "logrado": self.sello_identidad, "detalle": ""}]
            if self.tipo == "marca":
                salida.append({"clave": "ruc", "titulo": "RUC revisado", "logrado": self.sello_ruc, "detalle": ""})
            return salida
        if self.perfil.tipo == Tipo.MAQUINISTA:
            return [
                {"clave": "identidad", "titulo": "DNI y domicilio revisados", "logrado": self.sello_identidad,
                 "detalle": ""},
                {"clave": "trabajo", "titulo": "Trabajo comprobado", "logrado": self.sello_trabajo,
                 "detalle": ""},
            ]
        return [
            {"clave": "direccion", "titulo": "Dirección verificada", "logrado": self.sello_direccion,
             "detalle": ""},
            {"clave": "capacidad", "titulo": "Capacidad comprobada", "logrado": self.sello_capacidad,
             "detalle": (f"{self.capacidad_total} máquinas" if self.capacidad_total else "")},
            {"clave": "personal", "titulo": "Personal trabajando", "logrado": self.sello_personal,
             "detalle": ""},
        ]

    @property
    def sellos_logrados(self):
        return sum(1 for s in self.sellos if s["logrado"])


class DocumentoVerificacion(models.Model):
    class Tipo(models.TextChoices):
        RECIBO = "recibo", "Recibo de luz o agua"
        PROPIEDAD = "propiedad", "Título o constancia de propietario"
        ALQUILER = "alquiler", "Contrato o recibo de alquiler"
        DNI = "dni", "DNI"
        MAQUINAS = "maquinas", "Fotos de las máquinas"
        PERSONAL = "personal", "Fotos del personal trabajando"
        TRABAJO = "trabajo", "Foto tuya trabajando en máquina"
        RUC = "ruc", "Ficha RUC"
        LICENCIA = "licencia", "Licencia municipal o de Defensa Civil"
        CERTIFICADO = "certificado", "Certificado de curso"

    verificacion = models.ForeignKey(Verificacion, on_delete=models.CASCADE, related_name="documentos")
    tipo = models.CharField(max_length=12, choices=Tipo.choices, db_index=True)
    archivo = models.FileField(upload_to=ruta_doc_verificacion, storage=almacen_privado)
    nombre = models.CharField(max_length=120, blank=True)
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["tipo", "id"]
        verbose_name = "documento de verificación"
        verbose_name_plural = "documentos de verificación"

    def __str__(self):
        return self.get_tipo_display()


from django.db.models.signals import post_delete  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(post_delete, sender=DocumentoVerificacion)
def _borrar_archivo_verificacion(sender, instance, **kwargs):
    if instance.archivo:
        instance.archivo.delete(save=False)


@receiver(post_delete, sender=MaquinaPerfil)
def _serie_libre_al_borrar(sender, instance, **kwargs):
    """Si se borra una máquina, la otra ficha que compartía su serie deja de estar marcada como repetida."""
    if instance.series:
        MaquinaPerfil.recalcular_repetidas(instance.series)
