import re
import uuid
from datetime import timedelta

from . import muestras
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.files.storage import storages
from django.db.models import Case, F, IntegerField, Q, When
from django.http import QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_POST

from directorio.models import Contacto, Zona, Prenda
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede_usuario, sin_limite
from sitio.models import Beneficio

from . import servicios
from cuentas.verificacion import celular_verificado, pedir_verificacion
from .models import Aviso, Pago, Plan

RE_CELULAR = re.compile(r"(?:\+?\s?51[\s.,\-/()]*)?(?:\d[\s.,\-/()]{0,2}){6,}\d")
RE_CELULAR_CORTO = re.compile(r"(?:(?i:cel\w*|whats?app\w*|wsp|llam\w*|escrib\w* al|al)\s*:?\s*)9[\d\s.\-]{4,}\d|\b9\d{2}[\s.\-]?\d{2,3}\s*$")

ORDENES_AVISOS = [("recientes", "Más recientes"), ("calificacion", "Mejor calificados"), ("resenas", "Más reseñas")]
CRITERIOS_AVISOS = {
    "recientes": ("-creado",),
    "calificacion": (F("perfil__puntaje_orden").desc(nulls_last=True), "-creado"),
    "resenas": (F("perfil__num_resenas").desc(nulls_last=True), "-creado"),
}


# Percy 27-11-2026: campos de «Vendo» / «Busco comprar». Cada uno dice cuándo se muestra (data-mostrar-si en campo.html)
COMERCIO = "tipo=venta,compra"
MOSTRAR_SI = {"categoria": COMERCIO, "tipo_maquina": COMERCIO + ";categoria=maquina", "marca": COMERCIO + ";categoria=maquina",
              "estado_item": "tipo=venta;categoria=maquina", "rubro": COMERCIO + ";categoria=insumo", "precio": COMERCIO,
              "imagen": COMERCIO, "pago": "tipo=personal,trabajo,servicio,taller"}


class AvisoForm(forms.ModelForm):
    class Meta:
        model = Aviso
        fields = ["tipo", "categoria", "tipo_maquina", "marca", "estado_item", "rubro", "titulo", "zona", "prenda", "detalle",
                  "precio", "imagen", "pago"]
        labels = {"tipo": "¿Qué necesitas?", "titulo": "Título del aviso", "zona": "¿Dónde?", "prenda": "Prenda principal",
                  "detalle": "Cuéntanos un poco más", "pago": "Remuneración", "categoria": "¿Qué vendes o buscas?",
                  "tipo_maquina": "Tipo de máquina", "marca": "Marca", "estado_item": "Estado", "rubro": "¿Qué es?",
                  "precio": "Precio en soles", "imagen": "Una foto"}
        help_texts = {
            "tipo": "Ya marcamos la opción según tu cuenta.",
            "titulo": "Una línea: qué necesitas y, si aplica, para qué prenda.",
            "zona": "El distrito donde se hará el trabajo.",
            "detalle": "Experiencia, modalidad (destajo o jornal) u horario. Sin celulares.",
            "pago": "Solo si quieres indicarla; puedes dejarlo vacío.",
        }
        widgets = {"titulo": forms.TextInput(attrs={"placeholder": "Ej.: Busco personal destajero o jornalero para polos"}),
                   "detalle": forms.Textarea(attrs={"rows": 4,
                                                    "placeholder": "Ej.: Personal con experiencia en confección de polos. "
                                                                   "Destajo o jornal, horario a coordinar."}),
                   "pago": forms.TextInput(attrs={"placeholder": "Ej.: S/ 35 por día"}),
                   "tipo": forms.RadioSelect, "categoria": forms.RadioSelect, "estado_item": forms.RadioSelect,
                   "marca": forms.TextInput(attrs={"placeholder": "Ej.: Juki, Siruba, Jack", "list": "marcas-maquina",
                                                   "autocomplete": "off"}),
                   "precio": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0", "step": "10", "placeholder": "Ej.: 1500"}),
                   "imagen": forms.FileInput(attrs={"accept": "image/*"}),
                   "prenda": forms.Select(attrs={"class": "form-select", "aria-label": "Prenda principal"})}

    def __init__(self, *args, rol=None, perfil=None, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        clave = perfil.tipo if perfil and perfil.tipo else rol
        permitidos = Aviso.TIPOS_POR_FICHA.get(clave, [Aviso.Tipo.TALLER])
        self.fields["tipo"].choices = [(t.value, t.label) for t in permitidos]
        self.fields["tipo"].initial = permitidos[0].value
        if len(permitidos) > 1:
            self.fields["tipo"].help_text = f"Ya marcamos «{permitidos[0].label}»; puedes cambiarla."
        else:
            self.fields["tipo"].help_text = "Ya está marcada según tu cuenta."
        self.fields["zona"].queryset = Zona.objects.filter(activo=True)
        self.fields["zona"].required = True
        self.fields["zona"].empty_label = "Elige el distrito"
        if perfil and perfil.zona_id:
            self.fields["zona"].initial = perfil.zona_id
        self.fields["prenda"].queryset = Prenda.objects.filter(activo=True).order_by("orden", "nombre")
        self.fields["prenda"].empty_label = "Elige la prenda (opcional)"
        self.fields["prenda"].required = False
        self.fields["prenda"].help_text = "Para «Busco taller»: la prenda principal ayuda a sugerir talleres especializados."
        # Vendo / Busco comprar: opcionales en el formulario; clean() exige lo que corresponde según el tipo
        from directorio.models import Rubro, TipoMaquina
        from directorio.busqueda import RUBROS_MAQUINA
        tm = self.fields["tipo_maquina"]
        # Percy 09-12-2026: toda recta es mecánica o automática (no «Recta» suelta ni «electrónica» aparte)
        tm.queryset = (TipoMaquina.objects.filter(activo=True).exclude(slug="recta").select_related("padre")
                       .order_by("orden", "nombre"))
        tm.label_from_instance = lambda t: f"— {t.nombre}" if t.padre_id else t.nombre
        tm.empty_label = "Elige el tipo"
        tm.help_text = "Recta: si corta el hilo sola o es electrónica, es automática; si no, mecánica."
        self.fields["rubro"].queryset = Rubro.objects.filter(activo=True).exclude(RUBROS_MAQUINA)
        self.fields["rubro"].empty_label = "Elige qué es"
        self.fields["categoria"].choices = list(Aviso.Categoria.choices)
        self.fields["estado_item"].choices = list(Aviso.EstadoItem.choices)
        self.fields["precio"].help_text = "Vacío = «a conversar». En «Busco comprar» es lo máximo que pagarías."
        self.fields["imagen"].help_text = "Con foto te escriben mucho más. Se le quitan los datos de ubicación."
        self.fields["marca"].help_text = "Si no sabes, déjalo vacío."
        for nombre, regla in MOSTRAR_SI.items():
            if nombre in self.fields:
                self.fields[nombre].mostrar_si = regla
                if nombre != "pago":
                    self.fields[nombre].required = False
        for nombre in ("categoria", "tipo_maquina"):  # clean() los exige cuando se ven: no decir «(opcional)»
            self.fields[nombre].obligatorio_si_se_ve = True
        muestras.agregar_campos(self)  # fotos y video de la muestra en «Busco taller» (03-12-2026)
        self.usuario = usuario

    def clean_imagen(self):
        foto = self.cleaned_data.get("imagen")
        if foto and hasattr(foto, "content_type"):
            from sitio.imagenes import limpiar
            return limpiar(foto)  # valida que sea imagen y le quita EXIF
        return foto

    def clean_precio(self):
        precio = self.cleaned_data.get("precio")
        if precio is not None and not (10 <= precio <= 500000):
            raise forms.ValidationError("Escribe el precio en soles, entre S/ 10 y S/ 500,000.")
        return precio

    def clean(self):
        datos = super().clean()
        tipo = datos.get("tipo")
        if tipo in (Aviso.Tipo.VENTA, Aviso.Tipo.COMPRA):
            cat = datos.get("categoria")
            if not cat:
                self.add_error("categoria", "Elige si es una máquina, telas e insumos o ropa por mayor.")
            elif cat == Aviso.Categoria.MAQUINA:
                if not datos.get("tipo_maquina"):
                    self.add_error("tipo_maquina", "Elige el tipo de máquina: así te encuentran en los filtros.")
                datos["rubro"] = None
            else:
                datos["tipo_maquina"], datos["marca"], datos["estado_item"] = None, "", ""
                if cat == Aviso.Categoria.ROPA:
                    datos["rubro"] = None
            if tipo == Aviso.Tipo.COMPRA:
                datos["estado_item"] = ""
            datos["pago"] = ""
        else:  # los demás avisos no llevan datos de venta
            datos.update(categoria="", tipo_maquina=None, marca="", estado_item="", rubro=None, precio=None, imagen=None)
        muestras.clean_muestra(self, datos, self.usuario)  # saca fotos/video de los datos del aviso
        return datos

    def clean_titulo(self):
        return self._sin_celular("titulo", self.cleaned_data["titulo"])

    def clean_detalle(self):
        return self._sin_celular("detalle", self.cleaned_data["detalle"])

    def clean_pago(self):
        return self._sin_celular("pago", self.cleaned_data["pago"])

    def _sin_celular(self, campo, valor):
        if RE_CELULAR.search(valor) or RE_CELULAR_CORTO.search(valor):
            raise forms.ValidationError("Quita el celular del texto; usa «Responder» para que te escriban.", code="celular")
        return valor


class PagoForm(forms.ModelForm):
    numero_operacion = forms.CharField(
        label="Número de operación", required=True, max_length=30,
        help_text="Cópialo de la captura; si no sale, escríbenos por WhatsApp con la captura.",
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
    )

    class Meta:
        model = Pago
        fields = ["metodo", "captura", "numero_operacion"]
        labels = {"metodo": "Pagaste con", "captura": "Captura del pago", "numero_operacion": "Número de operación"}
        widgets = {"metodo": forms.RadioSelect, "captura": forms.ClearableFileInput(attrs={"accept": "image/*"})}


def lista(request):
    if request.GET.get("mios") and not request.user.is_authenticated:
        return redirect(f"/cuenta/entrar/?next={request.get_full_path()}")
    from . import buscador
    tipo_dicho, resto = buscador.interpretar((request.GET.get("q") or "")[:80])
    if tipo_dicho and not any(request.GET.get(k) for k in ("mios", "conteo", "b")):  # b: ya se interpretó, un solo salto
        # Percy 13-12-2026: escribir «busco personal» es lo mismo que tocar esa pastilla (y se ve marcada)
        get = request.GET.copy()
        if get.get("tipo") != tipo_dicho:  # los filtros del tipo anterior (marca, oficio…) no pasan al nuevo
            get = QueryDict(mutable=True)
            if request.GET.get("orden"):
                get["orden"] = request.GET["orden"]
        get["tipo"] = tipo_dicho
        get.pop("q", None)
        get.pop("pagina", None)
        if resto:
            get["q"] = resto
        get["b"] = "1"  # vino de una frase: la lista explica qué está viendo y ofrece el otro lado
        return redirect(f"{request.path}?{get.urlencode()}")
    avisos = Aviso.vigentes().select_related("perfil", "zona", "autor", "autor__verificacion_cuenta").prefetch_related("adjuntos")
    tipo = request.GET.get("tipo")
    if tipo in Aviso.Tipo.values:
        avisos = avisos.filter(tipo=tipo)
    if request.GET.get("mios") and request.user.is_authenticated:
        avisos = (Aviso.objects.filter(Q(autor=request.user) | Q(autor__isnull=True, perfil__dueno=request.user))  # + los importados de su ficha
                  .exclude(estado=Aviso.Estado.OCULTO).select_related("perfil", "zona"))
    q = (request.GET.get("q") or "").strip()[:80]
    if q:
        avisos = buscador.filtrar(avisos, q)
    # Percy 07-12-2026: filtros laterales que cambian según el tipo (máquinas, personal, servicios, clientes…)
    from . import filtros as filtros_av
    tipo_f = tipo if tipo in Aviso.Tipo.values else None
    filtros_grupos, filtros_chips = [], []
    if not request.GET.get("mios"):
        base_f = avisos
        avisos = filtros_av.aplicar(avisos, request.GET, tipo_f)
        filtros_grupos = filtros_av.grupos(base_f, request.GET, tipo_f)
        filtros_chips = filtros_av.chips(filtros_grupos, request.GET)
    ids_pedidos = filtros_av.ids_pedidos(request.GET) if tipo_f == Aviso.Tipo.TALLER and not request.GET.get("mios") else None
    if request.GET.get("conteo"):  # el panel de filtros pide el número en vivo (celular: «Ver N avisos»)
        from django.http import JsonResponse

        from sitio.limites import excede, ip
        if excede(f"conteo:{ip(request)}", 120, 60):
            return JsonResponse({"n": None}, status=429)
        return JsonResponse({"n": avisos.count() + len(ids_pedidos or [])})
    orden = request.GET.get("orden")
    if orden not in CRITERIOS_AVISOS:
        orden = "recientes"
    if orden == "recientes":
        avisos = (avisos.annotate(destacado_oferta=Case(
            When(destacado_hasta__gt=timezone.now(), then=1), default=0, output_field=IntegerField()))
            .order_by("-destacado_oferta", *CRITERIOS_AVISOS[orden]))
    else:
        avisos = avisos.order_by(*CRITERIOS_AVISOS[orden])
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo="Avisos", total=avisos.count(), por_pagina=20, que="avisos")
    pagina = Paginator(avisos, 20).get_page(request.GET.get("pagina"))
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    pedidos = contexto_pedidos(request, "lista", ids=ids_pedidos) if ids_pedidos is not None else {}
    # Claude 27-11-2026 (laterales): cuántos avisos vigentes hay de cada tipo, para la barra lateral de Avisos
    from django.db.models import Count
    conteo_tipos = dict(Aviso.vigentes().values_list("tipo").annotate(n=Count("id")))
    # Percy 04-12-2026: "Busco taller" suma avisos de ChambaTex + pedidos de clientes importados de FB (contactables)
    pedidos_contactables = 0
    # Percy 07-12-2026 («sale 0 pero sí existen»): antes solo se sumaban si había algún aviso propio de «Busco taller»
    from .models import PedidoVisto
    pedidos_contactables = PedidoVisto.contactables().count()
    conteo_tipos[Aviso.Tipo.TALLER] = conteo_tipos.get(Aviso.Tipo.TALLER, 0) + pedidos_contactables
    # Pasar desglose para el template (icono y origen)
    tipos_lateral = []
    for v, e in Aviso.Tipo.choices:
        n = conteo_tipos.get(v, 0)
        icono = Aviso.ICONOS.get(v, "ph-megaphone")
        # Para "taller", incluir desglose de origen
        desglose = None
        if v == Aviso.Tipo.TALLER:
            avisos_chambatex = conteo_tipos.get(v, 0) - pedidos_contactables
            desglose = {"chambatex": avisos_chambatex, "fb": pedidos_contactables}
        # al cambiar de tipo se quitan los filtros del tipo anterior (marca, oficio…): solo se conserva la búsqueda
        url_tipo = "?" + urlencode({k: val for k, val in (("tipo", v), ("q", q)) if val})
        if v == Aviso.Tipo.TALLER:  # Percy 07-12-2026: «Busco taller» son los CLIENTES (marcas que buscan taller)
            e = "Pedidos de clientes"  # No confundir con «Busco taller», que lleva al directorio.
        tipos_lateral.append({"valor": v, "etiqueta": e, "conteo": n, "icono": icono, "desglose": desglose, "url": url_tipo})
    # council UX 07-12-2026: en el celular «Busco taller (clientes)» va justo después de «Todos», no fuera de la pantalla
    tipos_lateral.sort(key=lambda t: t["valor"] != Aviso.Tipo.TALLER)
    venta_maquinas = tipo == Aviso.Tipo.VENTA and request.GET.get("categoria") == "maquina"
    # La categoría base tiene su propia página canónica; la búsqueda y las combinaciones siguen fuera del índice.
    sin_filtros_adicionales = all(
        k in {"tipo", "categoria", "b"} or k.startswith("utm_") for k in request.GET
    )
    no_indexar = bool(filtros_chips) or bool(q) or bool(request.GET.get("mios"))
    if (venta_maquinas and sin_filtros_adicionales and pagina.paginator.count
            and request.GET.getlist("categoria") == ["maquina"] and request.GET.getlist("tipo") == ["venta"]):
        no_indexar = False
    if q and (pagina.paginator.count or ids_pedidos):
        request.paso_producto = "busqueda_util"
    return render(request, "avisos/lista.html", {**pedidos, "pagina": pagina, "tipos": Aviso.Tipo.choices, "tipo": tipo, "cupo": cupo,
                                                 "tipos_lateral": tipos_lateral, "total_vigentes": sum(conteo_tipos.values()) - pedidos_contactables,  # council 07-12-2026: «Todos» = lo que lista
                                                  "ordenes": ORDENES_AVISOS, "orden": orden, "q": q,
                                                  "filtros_grupos": filtros_grupos, "filtros_chips": filtros_chips,
                                                  "n_resultados": pagina.paginator.count + len(ids_pedidos or []),
                                                  "venta_maquinas": venta_maquinas,
                                                  "ropa": tipo in Aviso.TIPOS_COMERCIO and request.GET.get("categoria") == Aviso.Categoria.ROPA,
                                                  "filtros_titulo": " · ".join(c["texto"].split(": ", 1)[1] for c in filtros_chips),
                                                  "url_todos": "?" + urlencode({"q": q}) if q else "?",
                                                  "tipo_nombre": next((t["etiqueta"] for t in tipos_lateral if t["valor"] == tipo), ""),
                                                  "explicar": request.GET.get("b") == "1" and not request.GET.get("mios"),
                                                  "sugerencia": buscador.sugerir(q) if q and not (pagina.paginator.count or ids_pedidos) else "",
                                                  # council 07-12-2026: limpiar filtros conserva tipo y búsqueda
                                                  "url_limpiar": "?" + urlencode({k: val for k, val in (
                                                      ("tipo", tipo), ("categoria", "maquina" if venta_maquinas else ""), ("q", q)
                                                  ) if val}),
                                                  # URLs con filtros no se indexan (evita texto ajeno en Google)
                                                  **({"indexable": False} if no_indexar else {}),
                                                  "oferta": _oferta(request) if request.GET.get("mios") else None})


def pedidos_anotados(u, pk=None, ids=None):
    """Pedidos contactables (con WhatsApp, enlace o Messenger) con n_contactos, ya_escribi, libres y sin_respuesta.
    Lo comparten la lista (portadas) y la página de cada pedido (Percy 06-12-2026)."""
    from django.db.models import Count, Exists, OuterRef

    from .models import PedidoContacto, PedidoVisto
    # Claude 29-11-2026: con annotate(Count) Django ignora Meta.ordering (GROUP BY): salían 40 en cualquier orden
    qs = (PedidoVisto.recientes().exclude(whatsapp="", enlace="", facebook="").annotate(n_contactos=Count("contactos"))
          .order_by("-publicado", "-pk"))
    if pk is not None:
        qs = qs.filter(pk=pk)
    if ids is not None:  # filtros de Clientes (prenda, zona, fecha): avisos/filtros.py
        qs = qs.filter(pk__in=ids)
    if u.is_authenticated:
        qs = qs.annotate(ya_escribi=Exists(PedidoContacto.objects.filter(pedido=OuterRef("pk"), usuario=u)))
    pedidos = list(qs[:40])
    limite_sin_respuesta = timezone.now() - timedelta(hours=servicios.HORAS_SIN_RESPUESTA)
    for p in pedidos:
        p.libres = max(0, PedidoVisto.MAX_TALLERES - p.n_contactos)
        p.sin_respuesta = not p.n_contactos and p.publicado <= limite_sin_respuesta
    return pedidos


def pedido_detalle(request, pk):
    """Un pedido de cliente con su enlace propio (Percy 06-12-2026): la lista muestra la portada (foto del lead) y aquí
    va el detalle, el mensaje listo y los botones. Nunca el celular ni el texto del post (Ley 29733)."""
    from django.http import Http404
    encontrados = pedidos_anotados(request.user, pk=pk)
    if not encontrados:
        raise Http404
    ctx = contexto_pedidos(request, "detalle")
    ctx["p"] = encontrados[0]
    if ctx["es_equipo"]:  # la sube la carga de leads (sitio/buzon_consumidor.py › guardar_originales)
        ruta = f"leads/pedido-{pk}.webp"
        try:
            ctx["captura"] = ruta if storages["privado"].exists(ruta) else ""
        except OSError:  # sin respuesta del almacén, el pedido se abre igual
            ctx["captura"] = ""
    return render(request, "avisos/pedido.html", ctx)


def contexto_pedidos(request, modo, ids=None):
    """Pedidos de clientes vistos en grupos (Percy 25-11-2026, «los 3») para includes/pedidos_vistos.html.
    Con cuenta: ver su publicación y escribirle por WhatsApp (máx. PedidoVisto.MAX_TALLERES talleres)."""
    from .models import PedidoVisto
    u = request.user
    pedidos = []
    if modo == "lista":
        pedidos = pedidos_anotados(u, ids=ids)[:40]
    rol = getattr(u, "rol", "") if u.is_authenticated else ""
    acceso = servicios.acceso_pedidos(u, request)  # Ilimitado: todos; paquete/prueba: 3 por semana; sin plan: 1
    return {"resumen": PedidoVisto.resumen(), "modo": modo, "pedidos": pedidos, "n_pedidos": len(ids) if ids is not None else None, "max_talleres": PedidoVisto.MAX_TALLERES,
            "acceso": acceso, "gratis_semana": servicios.pedidos_gratis_semana(),
            "beneficios_contactos": Beneficio.disponibles(u, Beneficio.Tipo.CONTACTOS) if u.is_authenticated else 0,
            "es_taller": rol in ("taller", "proveedor"), "es_maquinista": rol == "maquinista", "es_visitante": not u.is_authenticated,
            "es_equipo": u.is_authenticated and u.is_staff}


@login_required
def postulantes(request, pk):
    """Quién postuló a mi aviso. Sin celulares: la conversación sigue en Mensajes o WhatsApp."""
    aviso = get_object_or_404(Aviso.objects.select_related("perfil", "autor"),
                              Q(autor=request.user) | Q(perfil__dueno=request.user), pk=pk)
    posts, vistos = [], set()  # una fila por persona aunque haya tocado varias veces (Claude 27-11-2026)
    for c in (Contacto.objects.filter(aviso_id=aviso.pk).select_related("usuario").order_by("-destacada", "-creado")):
        if c.usuario_id not in vistos:
            vistos.add(c.usuario_id)
            posts.append(c)
    return render(request, "avisos/postulantes.html", {"aviso": aviso, "postulantes": posts})


def _oferta(request):
    """Embudo (docs/PLAN_EMBUDO.md): en «Mis avisos», ofrecer el plan en el momento justo, sin tapar nada.
    «nuevo»: acaba de publicar su aviso gratis. «vencido»: se le venció y no tiene otro activo."""
    u = request.user
    if not u.is_authenticated or sin_limite(u) or servicios.suscripciones_vigentes(u).exists():  # con plan o en la prueba: nada
        return None
    mios = Aviso.objects.filter(autor=u).exclude(estado=Aviso.Estado.OCULTO)
    if request.GET.get("nuevo") and mios.filter(suscripcion__isnull=True).order_by("-creado").first():
        return "nuevo"
    if not Aviso.vigentes().filter(autor=u).exists() and mios.filter(vence__lte=timezone.now()).exists():
        return "vencido"
    return None


def _llenar_desde_armado(form, codigo, cantidad):
    """Prellena el pedido con la prenda y la cantidad que la persona acaba de calcular en /armado/."""
    from armado.models import PrendaArmado
    from armado.views import _cantidad
    prenda = PrendaArmado.objects.filter(codigo=str(codigo)[:60], activa=True).select_related("prenda_catalogo").first()
    if not prenda:
        return
    n = _cantidad(cantidad)
    nombre = prenda.nombre_mostrar
    form.fields["titulo"].initial = f"Busco taller para coser {n:,} {nombre[:1].lower() + nombre[1:]}"[:90]
    form.fields["detalle"].initial = f"Cantidad: {n:,} prendas ({nombre}). Necesito el servicio de costura."
    if prenda.prenda_catalogo_id and "prenda" in form.fields:
        form.fields["prenda"].initial = prenda.prenda_catalogo_id


@login_required
def nuevo(request):
    """Publicar aviso(s). Si viene 'lote' en POST, crea múltiples avisos (una prenda = un aviso)."""
    from chat.grupo import BORRADOR, borrador_vigente

    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para publicar avisos.")
    cupo = servicios.cupo(request.user)
    if not cupo.puede:
        messages.info(request, cupo.texto + " Elige un plan para seguir publicando.")
        return redirect("avisos:planes")
    perfil = request.user.perfiles.first() if request.user.tiene_ficha_propia else None
    form = AvisoForm(request.POST or None, request.FILES or None, rol=request.user.rol, perfil=perfil, usuario=request.user)
    pedido = request.GET.get("tipo", "")  # 25-11-2026: «Tengo un taller y busco personal» llega con ?tipo=personal
    tipos = {v for v, _ in form.fields["tipo"].choices}
    if request.method == "GET" and pedido in tipos:
        form.fields["tipo"].initial = pedido
    if request.method == "GET" and request.GET.get("categoria") in Aviso.Categoria.values:  # «Vender mi máquina»
        form.fields["categoria"].initial = request.GET["categoria"]
    if request.method == "GET" and request.GET.get("armado"):  # Claude 09-12-2026: viene del estimador de /armado/
        _llenar_desde_armado(form, request.GET.get("armado"), request.GET.get("cantidad"))

    borrador = borrador_vigente(request.session)
    desde_grupo = request.GET.get("grupo") == "1" or bool(borrador)
    if request.method == "GET" and request.GET.get("grupo") == "1" and borrador:
        texto = borrador["texto"]
        form.fields["titulo"].initial = texto.splitlines()[0][:90] if texto else ""
        form.fields["detalle"].initial = texto
        if pedido not in tipos and borrador["tipo"] in tipos:
            form.fields["tipo"].initial = borrador["tipo"]
    if request.method == "POST":
        if request.POST.getlist("prendas") and form.is_valid():  # flujo multi-aviso: solo si marcó prendas
            return _nuevo_lote(request, cupo, perfil, form, desde_grupo=desde_grupo)
        elif form.is_valid():
            if excede_usuario(request.user, "aviso", 20, 3600):
                form.add_error(None, "Publicaste muchos avisos seguidos. Espera un momento.")
            else:
                try:
                    aviso = servicios.publicar(request.user, perfil=perfil, desde_grupo=desde_grupo, **form.cleaned_data)
                    if borrador:
                        request.session.pop(BORRADOR, None)
                    muestras.guardar(aviso, form)
                except PermissionError as e:
                    messages.warning(request, str(e))
                    return redirect("avisos:planes")
                messages.success(request, "Tu aviso ya está publicado.")
                return redirect("/avisos/?mios=1&nuevo=1")

    from directorio.maquinas import MARCAS
    from directorio.models import Prenda
    prendas = Prenda.objects.filter(activo=True).order_by("orden", "nombre")
    avisos_restantes = cupo.suscripcion.avisos_restantes if cupo.suscripcion and cupo.suscripcion.avisos_restantes is not None else None
    return render(request, "avisos/nuevo.html", {"form": form, "cupo": cupo, "marcas": MARCAS,
                                                 "prendas": prendas, "avisos_restantes": avisos_restantes})


def _nuevo_lote(request, cupo, perfil, form, desde_grupo=False):
    """Crea múltiples avisos a partir de un lote (una prenda = un aviso)."""
    from chat.grupo import BORRADOR

    if excede_usuario(request.user, "aviso", 20, 3600):
        form.add_error(None, "Publicaste muchos avisos seguidos. Espera un momento.")
        from directorio.maquinas import MARCAS
        from directorio.models import Prenda
        prendas = Prenda.objects.filter(activo=True).order_by("orden", "nombre")
        return render(request, "avisos/nuevo.html", {"form": form, "cupo": cupo, "marcas": MARCAS,
                                                     "prendas": prendas, "avisos_restantes": cupo.suscripcion.avisos_restantes if cupo.suscripcion else None})

    prendas_seleccionadas = request.POST.getlist("prendas")
    if not prendas_seleccionadas:
        form.add_error(None, "Elige al menos una prenda.")
        from directorio.maquinas import MARCAS
        from directorio.models import Prenda
        prendas = Prenda.objects.filter(activo=True).order_by("orden", "nombre")
        return render(request, "avisos/nuevo.html", {"form": form, "cupo": cupo, "marcas": MARCAS,
                                                     "prendas": prendas, "avisos_restantes": cupo.suscripcion.avisos_restantes if cupo.suscripcion else None})

    # validar cupo: cada prenda = 1 aviso
    cupo_disp = cupo.suscripcion.avisos_restantes if cupo.suscripcion and cupo.suscripcion.avisos_restantes is not None else 1
    if len(prendas_seleccionadas) > cupo_disp:
        form.add_error(None, f"Solo tienes cupo para {cupo_disp} aviso{'s' if cupo_disp > 1 else ''}. Elige menos prendas o mejora tu plan.")
        from directorio.maquinas import MARCAS
        from directorio.models import Prenda
        prendas = Prenda.objects.filter(activo=True).order_by("orden", "nombre")
        return render(request, "avisos/nuevo.html", {"form": form, "cupo": cupo, "marcas": MARCAS,
                                                     "prendas": prendas, "avisos_restantes": cupo_disp})

    # datos base (sin prendas ni campos que cambian por aviso)
    datos_base = form.cleaned_data.copy()  # ya validado antes de entrar al lote
    # quitamos campos que no van en los avisos del lote
    for k in ("prendas", "lote", "csrfmiddlewaretoken"):
        datos_base.pop(k, None)

    lote_id = uuid.uuid4()

    avisos_creados = []
    for prenda_id in prendas_seleccionadas:
        datos = datos_base.copy()
        datos["prenda_id"] = prenda_id  # se usa en clean() si el form lo espera
        datos["lote_id"] = lote_id
        try:
            aviso = servicios.publicar(request.user, perfil=perfil, desde_grupo=desde_grupo, **datos)
            avisos_creados.append(aviso)
            if desde_grupo:
                request.session.pop(BORRADOR, None)
        except PermissionError as e:
            messages.warning(request, str(e))
            return redirect("avisos:planes")

    if len(avisos_creados) == 1:
        messages.success(request, "Tu aviso ya está publicado.")
    else:
        messages.success(request, f"Se publicaron {len(avisos_creados)} avisos (uno por prenda).")
    return redirect("/avisos/?mios=1&nuevo=1")


@login_required
@require_POST
def firmar_video(request):
    """El navegador pide permiso para subir el video de la muestra directo a Supabase (03-12-2026)."""
    from django.http import JsonResponse
    if excede_usuario(request.user, "video-muestra", 5, 3600):
        return JsonResponse({"error": "Subiste muchos videos seguidos. Espera un momento."}, status=429)
    try:
        tamano = int(request.POST.get("tamano") or 0)
    except ValueError:
        tamano = 0
    try:
        datos = muestras.firmar_video(request.user, request.POST.get("tipo", ""), tamano)
    except Exception:
        datos = {"error": "No pudimos preparar la subida del video. Prueba otra vez."}
    return JsonResponse(datos, status=400 if datos.get("error") else 200)


def detalle(request, pk):
    """Un aviso solo, con su enlace propio (Claude 27-11-2026): antes se enlazaba a /avisos/?tipo=…#aviso-N y si no
    estaba en la página 1 de la lista caía arriba de todo. Lo usan las tarjetas de /maquinas/ y los «Vendo»."""
    from django.http import Http404
    aviso = get_object_or_404(Aviso.objects.select_related("perfil", "zona", "autor", "tipo_maquina", "rubro"), pk=pk)
    es_mio = request.user.is_authenticated and (aviso.autor_id == request.user.id
                                                 or (aviso.perfil_id and aviso.perfil.dueno_id == request.user.id))
    if not (aviso.vigente or es_mio) or aviso.estado == Aviso.Estado.OCULTO:
        raise Http404
    if aviso.es_comercio and aviso.categoria == Aviso.Categoria.ROPA:
        volver = f"/avisos/?tipo={aviso.tipo}&categoria=ropa"
    elif aviso.es_comercio:
        volver = "/maquinas/" if aviso.categoria == Aviso.Categoria.MAQUINA else "/tiendas/"
    else:
        volver = f"/avisos/?tipo={aviso.tipo}"
    return render(request, "avisos/detalle.html", {"a": aviso, "volver": volver})


@login_required
@require_POST
def pausar(request, pk):
    aviso = get_object_or_404(Aviso.objects.filter(Q(autor=request.user) | Q(autor__isnull=True, perfil__dueno=request.user)), pk=pk)
    if aviso.estado == Aviso.Estado.ACTIVO:
        aviso.estado = Aviso.Estado.PAUSADO
        messages.success(request, "Aviso pausado. Ya no se muestra.", extra_tags=f"deshacer:/avisos/{aviso.pk}/pausar/")
    elif aviso.estado == Aviso.Estado.PAUSADO:
        permiso = servicios.puede_reactivar(request.user, aviso)  # no se salta el cupo gratis
        if not permiso.puede:
            messages.warning(request, permiso.texto)
            return redirect("/avisos/?mios=1")
        aviso.estado = Aviso.Estado.ACTIVO
        messages.success(request, "Aviso visible otra vez.")
    aviso.save(update_fields=["estado"])
    return redirect("/avisos/?mios=1")


def planes(request):
    pendiente = request.user.is_authenticated and Pago.objects.filter(usuario=request.user, estado=Pago.Estado.PENDIENTE).select_related("plan").order_by("-creado").first()
    rechazado = request.user.is_authenticated and Pago.objects.filter(usuario=request.user, estado=Pago.Estado.RECHAZADO).select_related("plan").order_by("-creado").first()
    activos = list(servicios.suscripciones_vigentes(request.user)) if request.user.is_authenticated else []
    from . import alertas
    planes_visibles = Plan.objects.filter(activo=True)
    if getattr(request.user, "rol", "") != "maquinista" or not alertas.plan_en_venta():  # «Alerta al toque» solo les sirve a ellos
        planes_visibles = planes_visibles.exclude(codigo=alertas.PLAN_ALERTA)
    # council 14-12-2026: mientras no se venda se anuncia como «Muy pronto», solo a quien le sirve (y al equipo)
    alerta_pronto = None if alertas.plan_en_venta() or not (
        not request.user.is_authenticated or request.user.is_staff or request.user.rol == "maquinista") else alertas.plan_alerta()
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    # embudo: quien todavía no usó su prueba gratis ve que puede probar el plan completo
    from sitio.models import Configuracion
    dias = Configuracion.actual().dias_prueba
    puede_probar = bool(dias and servicios.plan_prueba()) and not activos and (
        not request.user.is_authenticated or (request.user.tiene_ficha_propia and not servicios.prueba(request.user)
                                              and not servicios.prueba_usada_en_dispositivo(request, request.user)))
    return render(request, "avisos/planes.html", {"planes": planes_visibles, "alerta": alertas.alerta_vigente(request.user), "pendiente": pendiente,
                                                   "rechazado": rechazado, "activos": activos, "cupo": cupo,
                                                   "dias_prueba": dias if puede_probar else 0, "plan_prueba": servicios.plan_prueba(),
                                                   "alerta_pronto": alerta_pronto,
                                                   "cupo_pedidos_gratis": servicios.pedidos_gratis_semana(),
                                                   "cupo_pedidos_normal": servicios.PEDIDOS_GRATIS_SEMANA,
                                                   "cupo_pedidos_paquete": servicios.PEDIDOS_SEMANA_PAQUETE,
                                                   "fin_regalo_pedidos": servicios.LANZAMIENTO_HASTA if servicios.en_lanzamiento() else None})


@login_required
def pagar(request, codigo):
    from . import alertas
    es_alerta = codigo == alertas.PLAN_ALERTA
    plan = get_object_or_404(Plan.objects.filter(precio__gt=0), codigo=codigo, **({} if es_alerta else {"activo": True}))
    alerta = None
    if es_alerta:
        from sitio.novedades import perfil_de
        if not celular_verificado(request.user):  # el resumen va a ese celular: un dígito mal y le llega a otro
            return pedir_verificacion(request, "Confirma tu celular: ahí te llegarán las chambas.")
        alerta = alertas.estado(request.user, perfil_de(request.user))
        falta = alertas.falta_para_pagar(request.user, alerta)
        if falta:
            messages.info(request, falta)
            return redirect("para_ti")
    form = PagoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        if Pago.objects.filter(usuario=request.user, estado=Pago.Estado.PENDIENTE).count() >= 3:
            form.add_error(None, "Ya tienes 3 pagos por revisar. Espera a que los activemos.")
        else:
            pago = form.save(commit=False)
            pago.usuario, pago.plan, pago.monto = request.user, plan, plan.precio
            try:
                pago.save()
            except forms.ValidationError as e:
                form.add_error("captura", e)
            else:
                request.paso_producto = "pago_enviado"
                return redirect("avisos:pago_recibido", pk=pago.pk)
    return render(request, "avisos/pagar.html", {"plan": plan, "form": form, "es_alerta": es_alerta, "alerta": alerta})


@login_required
def pago_recibido(request, pk):
    pago = get_object_or_404(Pago.objects.select_related("plan"), pk=pk, usuario=request.user)
    from sitio.models import Configuracion

    from .alertas import PLAN_ALERTA, numero_alertas
    limite = pago.creado + timedelta(hours=Configuracion.actual().horas_activacion)
    return render(request, "avisos/pago_recibido.html", {"pago": pago, "limite": limite,
                                                          "es_alerta": pago.plan.codigo == PLAN_ALERTA, "numero_alertas": numero_alertas()})
